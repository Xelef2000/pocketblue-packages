"""Portable bounded inference program with caller-provided private model data.

This is an inference execution mechanism, not newly trained model parameters.
Operations preserve binary64 addition order and the Entry missing-tag ABI.
There is no ELF reader, native-code execution or device access here.
"""
import math
import struct

from pen_decision_graph import as_double
FEATURE_BASE = (1 << 64)-4096


def double_bits(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


class DecisionProgram:
    def __init__(self, operations, constants):
        if not operations or len(operations) > 100000:
            raise ValueError('Invalid model program size')
        self.operations = tuple(tuple(op) for op in operations)
        self.constants = dict(constants)
        for address, value in self.constants.items():
            if type(address) is not int or address < 0:
                raise ValueError('Invalid constant key')
            as_double(value)

    def evaluate_bits(self, features, *, observer=None):
        if len(features) != 25:
            raise ValueError('Expected 25 feature words')
        for value in features:
            as_double(value)
        registers = {'zero': 0, 'r0': FEATURE_BASE}
        saved = {}
        negative = zero = False
        pc = 0

        def predicate(name):
            if name == 'mi':
                return negative
            if name == 'pl':
                return not negative
            if name == 'eq':
                return zero
            if name == 'ne':
                return not zero
            raise ValueError('Unsupported condition')

        for _ in range(100000):
            if not 0 <= pc < len(self.operations):
                raise ValueError('Model program escaped its bounds')
            op = self.operations[pc]
            if observer is not None:
                observer(pc, dict(registers), negative, zero)
            kind = op[0]
            if kind == 'save':
                for j, reg in enumerate(op[1]):
                    saved[op[2]+8*j] = registers.get(reg, 0)
            elif kind == 'restore':
                for j, reg in enumerate(op[1]):
                    registers[reg] = saved[op[2]+8*j]
            elif kind == 'literal':
                registers[op[1]] = op[2]
            elif kind == 'insert_bits':
                registers[op[1]] = (registers[op[1]] & op[2]) | op[3]
            elif kind == 'copy':
                registers[op[1]] = registers[op[2]] & ((1 << op[3])-1)
            elif kind == 'feature':
                registers[op[1]] = features[op[2]] & ((1 << op[3])-1)
                if len(op) > 4 and op[4] is not None:
                    registers[op[4]] += op[5]
            elif kind == 'lookup':
                _, dst, base, index, shift, offset, writeback = op
                address = registers[base]+offset+(0 if index is None else registers[index] << shift)
                if address not in self.constants:
                    raise ValueError('Unproved model constant access')
                registers[dst] = self.constants[address]
                if writeback:
                    registers[base] = address
            elif kind in ('integer_add', 'integer_shift'):
                _, dst, src, immediate, width = op
                value = registers[src]+immediate if kind == 'integer_add' else registers[src] << immediate
                registers[dst] = value & ((1 << width)-1)
            elif kind == 'missing_compare':
                value = ((registers[op[1]] & 0xffffffff)+1) & 0xffffffff
                negative, zero = bool(value & 0x80000000), value == 0
            elif kind == 'compare':
                a, b = as_double(registers[op[1]]), as_double(registers[op[2]])
                negative, zero = a < b, a == b
            elif kind == 'sum':
                a, b = as_double(registers[op[2]]), as_double(registers[op[3]])
                # Validated predictor additions operate on finite model leaves.
                if not math.isfinite(a) or not math.isfinite(b):
                    raise ValueError('Unverified nonfinite model addition')
                registers[op[1]] = double_bits(a+b)
            elif kind == 'select_bit':
                registers[op[1]] = int(predicate(op[2]))
            elif kind == 'select':
                registers[op[1]] = registers[op[2] if predicate(op[4]) else op[3]]
            elif kind == 'branch':
                if predicate(op[1]):
                    pc = op[2]
                    continue
            elif kind == 'jump':
                pc = op[1]
                continue
            elif kind == 'return':
                return registers[op[1]]
            else:
                raise ValueError('Unsupported inference operation')
            pc += 1
        raise ValueError('Model execution bound exceeded')
