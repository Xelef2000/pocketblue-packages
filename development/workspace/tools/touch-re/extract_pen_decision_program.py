"""Private pinned-model lowering with bounded static constant-address analysis.

Extracted operations/constants remain vendor-derived private artifacts. Reject
unproved loads and unsupported instructions instead of falling back to stock.
"""
from collections import deque

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM, ARM64_EXT_UXTW, ARM64_OP_FP

from pen_decision_program import DecisionProgram, FEATURE_BASE, double_bits

NEAR_SUPPORTED = {0xabf0a0: 1556, 0xabf6c4: 1844, 0xabdfb4: 2028, 0xabe7b0: 2272,
             0xabbc0c: 4472, 0xabcd94: 4624, 0xaba2d4: 6440, 0xab7b14: 10160}
SUPPORTED = {**NEAR_SUPPORTED, 0xa0b418: 12292, 0xa0e42c: 15944,
             0xa12284: 22056, 0xa178bc: 24412, 0xa1d828: 16872, 0xa21a20: 24992,
             0xabfe08: 18556, 0xac4694: 15616, 0xac83a4: 18892, 0xaccd80: 11872}
DELTA_SUPPORTED = {0xa27bd0: 98296, 0xa3fbd8: 103244, 0xa58f34: 132500,
                   0xa794d8: 103388, 0xa928c4: 79244, 0xaa5e60: 72868}
ALL_SUPPORTED = {**SUPPORTED, **DELTA_SUPPORTED}


def extract_program(runtime, address):
    if address not in ALL_SUPPORTED:
        raise ValueError('Unverified predictor')
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    decoder.detail = True
    size = ALL_SUPPORTED[address]
    instructions = list(decoder.disasm(bytes(runtime.uc.mem_read(address, size)), address))
    if len(instructions)*4 != size:
        raise ValueError('Incomplete predictor disassembly')
    # The pinned library has post-link load veneers outside symbol ranges.
    # Admit only exactly one floating load followed by a direct jump back into
    # this symbol, never arbitrary external instructions or function calls.
    veneers = set()
    for ins in list(instructions):
        if ins.mnemonic == 'b' and not address <= ins.operands[0].imm < address+size:
            target = ins.operands[0].imm
            if target in veneers:
                continue
            if not any(s['p_type'] == 'PT_LOAD' and s['p_flags'] & 1
                       and s['p_vaddr'] <= target and target+8 <= s['p_vaddr']+s['p_filesz']
                       for s in runtime.elf.iter_segments()):
                raise ValueError('Veneer is outside executable ELF data')
            extra = list(decoder.disasm(bytes(runtime.uc.mem_read(target, 8)), target))
            if (len(extra) != 2 or extra[0].mnemonic != 'ldr' or extra[1].mnemonic != 'b'
                    or not extra[0].reg_name(extra[0].operands[0].reg).startswith('d')
                    or not address <= extra[1].operands[0].imm < address+size):
                raise ValueError('Unsupported external veneer')
            instructions += extra
            veneers.add(target)
    addresses = {i.address: index for index, i in enumerate(instructions)}
    successors, predecessors = {}, {i: [] for i in range(len(instructions))}
    for index, ins in enumerate(instructions):
        name = ins.mnemonic
        if name == 'ret':
            targets = []
        elif name.startswith('b.') or name == 'b':
            target = addresses.get(ins.operands[0].imm)
            if target is None:
                raise ValueError('Unproved external control flow')
            targets = [target] if name == 'b' else [target, index+1]
        else:
            targets = [index+1]
        if any(t not in predecessors for t in targets):
            raise ValueError('Predictor falls outside symbol bounds')
        successors[index] = targets
        for target in targets:
            predecessors[target].append(index)
    reachable, pending = set(), [0]
    while pending:
        i = pending.pop()
        if i not in reachable:
            reachable.add(i)
            pending.extend(successors[i])
    degree = {i: sum(p in reachable for p in predecessors[i]) for i in reachable}
    queue = deque(i for i in reachable if degree[i] == 0)
    order = []
    while queue:
        i = queue.popleft()
        order.append(i)
        for t in successors[i]:
            degree[t] -= 1
            if degree[t] == 0:
                queue.append(t)
    if len(order) != len(reachable) or order[0] != 0:
        raise ValueError('Predictor control flow is not acyclic')
    constants, outputs, operations = {}, {}, [None]*len(instructions)
    saved_slots = {}

    def union(values):
        if any(v is None for v in values):
            return None
        merged = frozenset().union(*values)
        return merged if len(merged) <= 64 else None

    def load_constant(location):
        if not any(s['p_type'] == 'PT_LOAD' and not s['p_flags'] & 2
                   and s['p_vaddr'] <= location and location+8 <= s['p_vaddr']+s['p_filesz']
                   for s in runtime.elf.iter_segments()):
            raise ValueError('Constant load outside read-only ELF data')
        constants[location] = runtime.read(location, '<Q')[0]
        return constants[location]

    for index in order:
        ins = instructions[index]
        ops, name = ins.operands, ins.mnemonic
        parents = [outputs[p] for p in predecessors[index] if p in reachable]
        keys = set().union(*(p.keys() for p in parents)) if parents else set()
        state = {k: union([p.get(k) for p in parents]) for k in keys}
        state['zero'] = frozenset((0,))
        if index == 0:
            state['r0'] = frozenset((FEATURE_BASE,))
            state['stack'] = frozenset((0,))

        def register(operand):
            n = ins.reg_name(operand.reg)
            # Capstone 5.0.6 uses ABI aliases for these general registers.
            n = {'fp': 'x29', 'lr': 'x30'}.get(n, n)
            if n == 'sp':
                return 'stack'
            if n in ('xzr', 'wzr'):
                return 'zero'
            if n.startswith(('x', 'w')) and n[1:].isdigit():
                return 'r'+n[1:]
            if n.startswith('d') and n[1:].isdigit():
                return 'f'+n[1:]
            raise ValueError('Unsupported model register: '+n)

        def named(number):
            class Operand:
                reg = number
            return register(Operand())

        def width(op):
            return 32 if ins.reg_name(op.reg).startswith('w') else 64

        def put(dst, values):
            state[dst] = None if values is None else frozenset(values)

        memory = next((op for op in ops if op.type == ARM64_OP_MEM), None)
        if memory is not None and ins.reg_name(memory.mem.base) == 'sp':
            if name not in ('str', 'stp', 'ldr', 'ldp') or memory.mem.index:
                raise ValueError('Unsupported model stack access')
            store = name in ('str', 'stp')
            count = 2 if name in ('stp', 'ldp') else 1
            regs = tuple(register(op) for op in ops[:count])
            if any(not n.startswith('r') or not 19 <= int(n[1:]) <= 30 for n in regs):
                raise ValueError('Only callee-saved register stack slots are admitted')
            positions = state.get('stack')
            if positions is None or len(positions) != 1:
                raise ValueError('Unproved stack frame')
            sp = next(iter(positions))
            slot = sp+memory.mem.disp
            if not -96 <= slot < 0 or slot % 8 or slot+8*(count-1) >= 0:
                raise ValueError('Stack save exceeds bounded frame')
            if store:
                if index >= 6:
                    raise ValueError('Stack store outside prologue')
                for j, reg in enumerate(regs):
                    if slot+8*j in saved_slots:
                        raise ValueError('Overlapping saved registers')
                    saved_slots[slot+8*j] = reg
            else:
                for j, reg in enumerate(regs):
                    if saved_slots.get(slot+8*j) != reg:
                        raise ValueError('Unmatched callee-save restore')
                    put(reg, None)
            operation = ('save' if store else 'restore', regs, slot)
            if ins.writeback:
                immediate = ops[-1].imm if ops[-1].type == ARM64_OP_IMM else memory.mem.disp
                put('stack', (sp+immediate,))
        elif name == 'adrp':
            dst, value = register(ops[0]), ops[1].imm
            operation = ('literal', dst, value)
            put(dst, (value,))
        elif name == 'ldr':
            if ops[1].type != ARM64_OP_MEM:
                raise ValueError('Unsupported load')
            dst, base = register(ops[0]), named(ops[1].mem.base)
            offset = ops[1].mem.disp
            positions = state.get(base)
            subscript = named(ops[1].mem.index) if ops[1].mem.index else None
            indices = state.get(subscript) if subscript else frozenset((0,))
            shift = ops[1].shift.value
            if positions is not None and len(positions) == 1 and FEATURE_BASE <= next(iter(positions)) < FEATURE_BASE+200:
                feature_offset = next(iter(positions))+offset-FEATURE_BASE
                if subscript is not None or feature_offset % 8 or not 0 <= feature_offset < 200:
                    raise ValueError('Unverified feature access')
                operation = ('feature', dst, feature_offset//8, width(ops[0]),
                             base if ins.writeback else None, offset)
                put(dst, None)
            else:
                if (positions is None or indices is None or ops[1].ext not in (0, ARM64_EXT_UXTW)
                        or not ins.reg_name(ops[0].reg).startswith('d')):
                    raise ValueError(f'Unproved constant address at {ins.address:#x}')
                values = {load_constant(p+offset+(i << shift)) for p in positions for i in indices}
                operation = ('lookup', dst, base, subscript, shift, offset, ins.writeback)
                put(dst, values if len(values) <= 64 else None)
            if ins.writeback:
                if subscript is not None or len(ops) != 2 or dst == base:
                    raise ValueError('Unsupported memory writeback')
                put(base, (p+offset for p in positions))
        elif name in ('mov', 'fmov'):
            if name == 'fmov' and ops[1].type == ARM64_OP_FP:
                dst, value = register(ops[0]), double_bits(ops[1].fp)
                operation = ('literal', dst, value)
                put(dst, (value,))
            elif name == 'mov' and ops[1].type == ARM64_OP_IMM:
                dst, value = register(ops[0]), ops[1].imm & ((1 << width(ops[0]))-1)
                operation = ('literal', dst, value)
                put(dst, (value,))
            elif ops[1].type != ARM64_OP_REG:
                raise ValueError('Unsupported move')
            else:
                dst, src, bits = register(ops[0]), register(ops[1]), width(ops[0])
                operation = ('copy', dst, src, bits)
                values = state.get(src)
                put(dst, None if values is None else (v & ((1 << bits)-1) for v in values))
        elif name == 'movn':
            if ops[1].type != ARM64_OP_IMM or ops[1].imm != 0:
                raise ValueError('Unsupported complemented constant')
            dst, value = register(ops[0]), (1 << width(ops[0]))-1
            operation = ('literal', dst, value)
            put(dst, (value,))
        elif name in ('movz', 'movk'):
            if ops[1].type != ARM64_OP_IMM:
                raise ValueError('Unsupported immediate assembly')
            dst, shift = register(ops[0]), ops[1].shift.value
            mask = ((1 << width(ops[0]))-1) ^ (0xffff << shift)
            value = ops[1].imm << shift
            if name == 'movz':
                operation = ('literal', dst, value)
                put(dst, (value,))
            else:
                operation = ('insert_bits', dst, mask, value)
                source = state.get(dst)
                put(dst, None if source is None else ((v & mask) | value for v in source))
        elif name in ('add', 'lsl'):
            if ops[2].type != ARM64_OP_IMM:
                raise ValueError('Unsupported address operation')
            dst, src, value, bits = register(ops[0]), register(ops[1]), ops[2].imm, width(ops[0])
            operation = ('integer_add' if name == 'add' else 'integer_shift', dst, src, value, bits)
            source = state.get(src)
            put(dst, None if source is None else
                (((v+value if name == 'add' else v << value) & ((1 << bits)-1)) for v in source))
        elif name == 'cmn':
            if width(ops[0]) != 32 or ops[1].type != ARM64_OP_IMM or ops[1].imm != 1:
                raise ValueError('Unsupported missing comparison')
            operation = ('missing_compare', register(ops[0]))
        elif name == 'fcmp':
            operation = ('compare', register(ops[0]), register(ops[1]))
        elif name == 'fadd':
            dst = register(ops[0])
            operation = ('sum', dst, register(ops[1]), register(ops[2]))
            put(dst, None)
        elif name == 'cset':
            dst, condition = register(ops[0]), ins.op_str.rsplit(', ', 1)[-1]
            if condition not in ('mi', 'pl', 'eq', 'ne'):
                raise ValueError('Unsupported bit selection')
            operation = ('select_bit', dst, condition)
            put(dst, (0, 1))
        elif name == 'fcsel':
            dst, a, b = (register(op) for op in ops[:3])
            condition = ins.op_str.rsplit(', ', 1)[-1]
            if condition not in ('mi', 'pl', 'eq', 'ne'):
                raise ValueError('Unsupported floating selection')
            operation = ('select', dst, a, b, condition)
            put(dst, union([state.get(a), state.get(b)]))
        elif name in ('b.eq', 'b.ne', 'b.mi', 'b.pl'):
            operation = ('branch', name[2:], addresses[ops[0].imm])
        elif name == 'b':
            operation = ('jump', addresses[ops[0].imm])
        elif name == 'ret':
            if state.get('stack') != frozenset((0,)):
                raise ValueError('Unbalanced model stack frame')
            operation = ('return', 'f0')
        else:
            raise ValueError('Unsupported predictor operation: '+name)
        operations[index] = operation
        outputs[index] = state
    # Unreachable instructions cannot execute; retain explicit traps at those indices.
    operations = [op if op is not None else ('unreachable',) for op in operations]
    return DecisionProgram(operations, constants), {
        'instructions': len(operations), 'reachable': len(reachable), 'constants': len(constants)}
