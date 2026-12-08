"""Portable decision-graph evaluation with caller-supplied model data.

No trained parameters are included. Features are raw binary64 words: the Entry
ABI uses low-word 0xffffffff as a missing marker, independently of IEEE NaN.
Nodes are topologically ordered; children must precede their parent.
"""
import struct


def as_double(bits):
    if type(bits) is not int or not 0 <= bits < 1 << 64:
        raise ValueError('Expected binary64 word')
    return struct.unpack('<d', struct.pack('<Q', bits))[0]


class DecisionGraph:
    def __init__(self, nodes, root, feature_count=25):
        if not 0 < feature_count <= 256 or not nodes or len(nodes) > 100000:
            raise ValueError('Invalid graph bounds')
        self.nodes = tuple(tuple(n) for n in nodes)
        self.root, self.feature_count = root, feature_count
        if type(root) is not int or not 0 <= root < len(nodes):
            raise ValueError('Invalid graph root')
        for index, node in enumerate(self.nodes):
            kind = node[0] if node else None
            if kind == 'leaf' and len(node) == 2:
                as_double(node[1])
                continue
            if kind not in ('missing', 'less') or len(node) != (4 if kind == 'missing' else 5):
                raise ValueError('Unsupported graph node')
            if type(node[1]) is not int or not 0 <= node[1] < feature_count:
                raise ValueError('Invalid feature index')
            if kind == 'less':
                as_double(node[2])
            if any(type(child) is not int or not 0 <= child < index for child in node[-2:]):
                raise ValueError('Graph must be acyclic and topologically ordered')

    def evaluate_bits(self, features):
        if len(features) != self.feature_count:
            raise ValueError('Wrong feature vector length')
        for bits in features:
            as_double(bits)
        index = self.root
        while True:
            node = self.nodes[index]
            if node[0] == 'leaf':
                return node[1]
            bits = features[node[1]]
            test = ((bits & 0xffffffff) == 0xffffffff if node[0] == 'missing'
                    else as_double(bits) < as_double(node[2]))
            index = node[-2] if test else node[-1]
