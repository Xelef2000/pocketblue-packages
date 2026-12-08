import itertools
import math
import os
import random
import struct
import unittest

from pen_decision_graph import DecisionGraph, as_double


def bits(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]


class DecisionGraphTests(unittest.TestCase):
    def test_missing_is_not_nan(self):
        graph = DecisionGraph([('leaf', bits(1.)), ('leaf', bits(2.)),
                               ('less', 0, bits(0.), 0, 1),
                               ('missing', 0, 0, 2)], 3, 1)
        self.assertEqual(graph.evaluate_bits([bits(-1.)]), bits(1.))
        self.assertEqual(graph.evaluate_bits([bits(0.)]), bits(2.))
        self.assertEqual(graph.evaluate_bits([bits(float('nan'))]), bits(2.))
        self.assertEqual(graph.evaluate_bits([0x3ff00000ffffffff]), bits(1.))
        self.assertEqual(graph.evaluate_bits([0x7ff80000ffffffff]), bits(1.))

    def test_invalid_graphs(self):
        for nodes, root in [([], 0), ([('leaf', 0)], 1),
                            ([('missing', 0, 0, 0)], 0),
                            ([('leaf', 0), ('less', 25, 0, 0, 0)], 1),
                            ([('leaf', -1)], 0)]:
            with self.assertRaises(ValueError):
                DecisionGraph(nodes, root)
        graph = DecisionGraph([('leaf', 0)], 0)
        with self.assertRaises(ValueError):
            graph.evaluate_bits([0])

    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_extracted_predictor_against_stock(self):
        from extract_pen_decision_graph import SUPPORTED
        for address in SUPPORTED:
            with self.subTest(address=hex(address)):
                self.check_predictor(address)

    def check_predictor(self, address):
        from stock_runtime import StockRuntime
        from extract_pen_decision_graph import extract_graph
        from unicorn import arm64_const as arm
        r = StockRuntime(os.environ['DUO2_STOCK_LIBRARY'])
        graph, _ = extract_graph(r, address)
        features = r.alloc(200)
        indices = sorted({node[1] for node in graph.nodes if node[0] != 'leaf'})
        domains = {index: {bits(x) for x in (-math.inf, -1., -0., 0., 1., math.inf, math.nan)}
                   for index in indices}
        # Raw ABI missing markers, finite and NaN payloads, signed NaNs, and
        # exact split thresholds plus both adjacent representable doubles.
        for domain in domains.values():
            domain.update((0xffffffff, 0x3ff00000ffffffff, 0x7ff80000ffffffff,
                           0xfff8000000000000, 0x7ff0000000000001))
        for node in graph.nodes:
            if node[0] == 'less':
                value = as_double(node[2])
                domains[node[1]].update((node[2], bits(math.nextafter(value, -math.inf)),
                                        bits(math.nextafter(value, math.inf))))
        if math.prod(len(d) for d in domains.values()) <= 20000:
            values = list(itertools.product(*(sorted(domains[i]) for i in indices)))
        else:
            values = []
            for pos, index in enumerate(indices):
                for value in sorted(domains[index]):
                    for fill in (bits(0.), bits(-1.), 0xffffffff):
                        row = [fill]*len(indices)
                        row[pos] = value
                        values.append(tuple(row))
        rng = random.Random(address)
        values += [tuple(rng.getrandbits(64) for _ in indices) for _ in range(2000)]
        values += [tuple(rng.choice(sorted(domains[i])) for i in indices) for _ in range(2000)]
        for case, row in enumerate(values):
            vector = [0]*25
            for index, value in zip(indices, row):
                vector[index] = value
            r.write(features, '<25Q', *vector)
            r.call(address, features)
            self.assertEqual(graph.evaluate_bits(vector), r.uc.reg_read(arm.UC_ARM64_REG_D0), case)
            self.assertEqual(r.read(features, '<25Q'), tuple(vector))
