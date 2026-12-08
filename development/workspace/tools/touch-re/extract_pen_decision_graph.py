"""Private bounded symbolic extraction of four small pinned predictors.

This recovers model-dependent data, NOT redistributable/open-trained weights.
Only an explicitly supported instruction/semantic subset is accepted. Arithmetic
must resolve to constants; model feature values may only control decisions.
"""
import struct

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM, ARM64_EXT_UXTW

from pen_decision_graph import DecisionGraph, as_double

ADDRESS = 0xabf0a0
SIZE = 1556
SUPPORTED = {ADDRESS: SIZE, 0xabf6c4: 1844, 0xabdfb4: 2028, 0xabe7b0: 2272}


def extract_graph(runtime, address=ADDRESS):
    if address not in SUPPORTED:
        raise ValueError('Predictor has not been admitted to bounded extraction')
    size = SUPPORTED[address]
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    decoder.detail = True
    instructions = {i.address: i for i in decoder.disasm(
        bytes(runtime.uc.mem_read(address, size)), address)}
    if len(instructions)*4 != size:
        raise ValueError('Incomplete predictor disassembly')
    # Pinned post-link load veneer; returns directly into this predictor.
    if address == 0xabdfb4:
        instructions.update({i.address: i for i in decoder.disasm(
            bytes(runtime.uc.mem_read(0xc27948, 8)), 0xc27948)})
    nodes, interned, memo = [], {}, {}
    states = 0

    def intern(node):
        if node not in interned:
            interned[node] = len(nodes)
            nodes.append(node)
        return interned[node]

    def constant_read(address):
        if not any(s['p_type'] == 'PT_LOAD' and not s['p_flags'] & 2
                   and s['p_vaddr'] <= address and address+8 <= s['p_vaddr']+s['p_filesz']
                   for s in runtime.elf.iter_segments()):
            raise ValueError('Model constant outside read-only ELF data')
        return runtime.read(address, '<Q')[0]

    def known(condition, decisions):
        if condition[0] == 'truth':
            return condition[1]
        if condition in decisions:
            return decisions[condition]
        if condition[0] == 'less':
            threshold = as_double(condition[2])
            for previous, value in decisions.items():
                if previous[:2] == condition[:2]:
                    old = as_double(previous[2])
                    if value and old <= threshold:
                        return True
                    if not value and threshold <= old:
                        return False
        return None

    def visit(pc, registers, condition=None, path=frozenset(), decisions=None):
        nonlocal states
        decisions = {} if decisions is None else decisions
        key = (pc, tuple(sorted(registers.items())), condition, tuple(sorted(decisions.items())))
        if key in memo:
            return memo[key]
        states += 1
        if states > 100000:
            raise ValueError('Symbolic state bound exceeded')
        initial = key
        seen = set(path)

        def get(name):
            if name == 'x0':
                return ('features', 0)
            if name in ('wzr', 'xzr'):
                return ('integer', 0)
            if name.startswith('w'):
                value = registers['x'+name[1:]]
                if value[0] == 'raw_feature':
                    return ('tag', value[1])
                if value[0] in ('integer', 'address'):
                    return ('integer', value[1] & 0xffffffff)
                return value
            return registers[name]

        def put(name, value):
            if name.startswith('w'):
                name = 'x'+name[1:]
                if value[0] == 'integer':
                    value = ('integer', value[1] & 0xffffffff)
            registers[name] = value

        def split(yes_pc, no_pc, yes_regs, no_regs):
            answer = known(condition, decisions)
            if answer is not None:
                return visit(yes_pc if answer else no_pc,
                             yes_regs if answer else no_regs, condition, frozenset(seen), decisions)
            yes = visit(yes_pc, yes_regs, condition, frozenset(seen), {**decisions, condition: True})
            no = visit(no_pc, no_regs, condition, frozenset(seen), {**decisions, condition: False})
            return yes if yes == no else intern((*condition, yes, no))

        while True:
            if pc in seen or pc not in instructions:
                raise ValueError(f'Cyclic or out-of-range predictor control flow at {pc:#x}')
            seen.add(pc)
            ins = instructions[pc]
            ops = ins.operands
            name = ins.mnemonic
            reg = lambda op: ins.reg_name(op.reg)
            if name == 'adrp':
                if ops[1].type != ARM64_OP_IMM:
                    raise ValueError('Unsupported page address')
                put(reg(ops[0]), ('address', ops[1].imm))
            elif name == 'ldr':
                if ops[1].type != ARM64_OP_MEM:
                    raise ValueError('Unsupported load')
                dest = reg(ops[0])
                base = ins.reg_name(ops[1].mem.base)
                offset = ops[1].mem.disp
                if ops[1].mem.index:
                    index = get(ins.reg_name(ops[1].mem.index))
                    if index[0] != 'integer' or ops[1].ext not in (0, ARM64_EXT_UXTW):
                        raise ValueError('Unsupported load index')
                    offset += index[1] << ops[1].shift.value
                if get(base)[0] == 'features':
                    if offset % 8 or not 0 <= offset < 200:
                        raise ValueError('Unsupported feature offset')
                    if dest.startswith('w'):
                        value = ('tag', offset//8)
                    elif dest.startswith('d'):
                        value = ('feature', offset//8)
                    else:
                        raise ValueError('Unsupported feature width')
                else:
                    base_value = get(base)
                    if base_value[0] != 'address' or not dest.startswith('d'):
                        raise ValueError('Unsupported constant load')
                    value = ('constant', constant_read(base_value[1]+offset))
                put(dest, value)
            elif name == 'cmn':
                value = get(reg(ops[0]))
                if value[0] not in ('tag', 'integer') or ops[1].type != ARM64_OP_IMM or ops[1].imm != 1:
                    raise ValueError('Unsupported missing-tag test')
                condition = (('missing', value[1]) if value[0] == 'tag'
                             else ('truth', value[1] == 0xffffffff))
            elif name == 'fcmp':
                a, b = (get(reg(op)) for op in ops)
                if a[0] != 'feature' or b[0] != 'constant':
                    raise ValueError('Unsupported feature comparison')
                condition = ('less', a[1], b[1])
            elif name in ('b.eq', 'b.ne', 'b.mi', 'b.pl'):
                expected = 'missing' if name in ('b.eq', 'b.ne') else 'less'
                if condition is None or condition[0] not in (expected, 'truth'):
                    raise ValueError('Unsupported condition flags')
                target = ops[0].imm
                yes_pc, no_pc = (pc+4, target) if name in ('b.pl', 'b.ne') else (target, pc+4)
                result = split(yes_pc, no_pc, registers.copy(), registers.copy())
                break
            elif name == 'b':
                pc = ops[0].imm
                continue
            elif name == 'fadd':
                a, b = (get(reg(op)) for op in ops[1:])
                if a[0] != 'constant' or b[0] != 'constant':
                    raise ValueError('Feature-dependent arithmetic is unsupported')
                value = as_double(a[1])+as_double(b[1])
                put(reg(ops[0]), ('constant', struct.unpack('<Q', struct.pack('<d', value))[0]))
            elif name == 'fmov':
                if ops[1].type != ARM64_OP_REG:
                    raise ValueError('Unsupported floating move')
                value = get(reg(ops[1]))
                if reg(ops[0]).startswith('x'):
                    if value[0] not in ('feature', 'constant'):
                        raise ValueError('Unsupported floating to integer move')
                    value = ('raw_feature' if value[0] == 'feature' else 'integer', value[1])
                elif value[0] == 'integer':
                    value = ('constant', value[1])
                else:
                    raise ValueError('Unsupported integer to floating move')
                put(reg(ops[0]), value)
            elif name == 'movn':
                if ops[1].type != ARM64_OP_IMM or ops[1].imm != 0:
                    raise ValueError('Unsupported complemented immediate')
                put(reg(ops[0]), ('integer', 0xffffffffffffffff))
            elif name == 'mov':
                if ops[1].type != ARM64_OP_REG:
                    raise ValueError('Unsupported move')
                put(reg(ops[0]), get(reg(ops[1])))
            elif name in ('add', 'lsl'):
                a = get(reg(ops[1]))
                if a[0] not in ('address', 'integer') or ops[2].type != ARM64_OP_IMM:
                    raise ValueError('Unsupported pointer arithmetic')
                value = a[1]+ops[2].imm if name == 'add' else a[1] << ops[2].imm
                put(reg(ops[0]), (a[0], value))
            elif name in ('cset', 'fcsel'):
                if condition is None or condition[0] != 'less' or not ins.op_str.endswith(', mi'):
                    raise ValueError('Unsupported conditional selection')
                destination = reg(ops[0])
                yes_value, no_value = ((('integer', 1), ('integer', 0)) if name == 'cset'
                                      else (get(reg(ops[1])), get(reg(ops[2]))))
                put(destination, yes_value)
                yes_registers = registers.copy()
                put(destination, no_value)
                result = split(pc+4, pc+4, yes_registers, registers.copy())
                break
            elif name == 'ret':
                value = registers['d0']
                if value[0] != 'constant':
                    raise ValueError('Nonconstant model leaf')
                result = intern(('leaf', value[1]))
                break
            else:
                raise ValueError('Unsupported predictor instruction: '+name)
            pc += 4
        memo[initial] = result
        return result

    root = visit(address, {})
    return DecisionGraph(nodes, root), {'symbolic_states': states, 'nodes': len(nodes)}
