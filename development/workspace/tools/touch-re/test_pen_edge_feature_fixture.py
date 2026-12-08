import unittest
import hashlib
import importlib.util
import os
import struct
from pathlib import Path

from pen_edge_feature_fixture import FIELDS, validate_edge_feature_state


class EdgeFeatureFixtureTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private oracle not supplied')
    def test_fixture_targets_only_cache_and_lift_preserves_it(self):
        from pen_position_fixture import seed_position
        from stock_runtime import SHA256
        spec = importlib.util.spec_from_file_location('pen_init', Path(__file__).with_name('probe-pen-init.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        r, manager, _ = module.initialize(os.environ['DUO2_STOCK_LIBRARY'],
                                         stats_counters=True, project_models=True)
        obj = manager + 0x1ce8
        config = r.symbol('PS_CFG_DATA_Zeta')
        state = dict(position_elf_address=obj, coefficient_config_offset=r.read(obj, '<Q')[0]+4-config,
                     history_hex=bytes(44).hex(), positions_hex=bytes(32).hex(), entry_field_hex='00',
                     vendor_index_hex=bytes(4).hex(), edge_feature_state_version=1,
                     edge_features_x_hex=(b'\x11' * 136).hex(), edge_features_y_hex=(b'\x22' * 136).hex())
        snapshot = dict(library_sha256=SHA256, tip_offset_state=state,
                        config_sha256=hashlib.sha256(bytes(r.uc.mem_read(config, 41088))).hexdigest())
        before = bytes(r.uc.mem_read(obj, 0xe00))
        seed_position(r, manager, snapshot, SHA256, 'edge_features')
        expected = before[:0x5d0] + b'\x11'*136 + b'\x22'*136 + before[0x6e0:]
        self.assertEqual(bytes(r.uc.mem_read(obj, 0xe00)), expected)
        r.call(0x663d6c, obj, r.alloc(0x200))
        self.assertEqual(bytes(r.uc.mem_read(obj+0x5d0, 272)), expected[0x5d0:0x6e0])
        from pen_estimator_fixture import FIELDS as ESTIMATOR_FIELDS
        state.update({name + '_hex': bytes(struct.calcsize(fmt)).hex()
                      for name, (_, fmt) in ESTIMATOR_FIELDS.items()})
        state['estimator_state_version'] = 1
        ring = struct.pack('<2d2IB', 3., 3., 0, 0, 0)
        state['estimator_ring_history_hex'] = ring.hex()
        before_ring = bytes(r.uc.mem_read(obj, 0xe00))
        seed_position(r, manager, snapshot, SHA256, 'ring_history')
        self.assertEqual(bytes(r.uc.mem_read(obj, 0xe00)),
                         before_ring[:0x30] + ring + before_ring[0x49:])

    def test_exact_spans_preserve_bits(self):
        state = dict(edge_feature_state_version=1,
                     edge_features_x_hex=bytes(range(136)).hex(),
                     edge_features_y_hex=(b'\xff' * 136).hex())
        values = validate_edge_feature_state(state)
        self.assertEqual(values, {0x5d0: bytes(range(136)), 0x658: b'\xff' * 136})
        self.assertEqual(0x5d0 + 136, 0x658)
        self.assertEqual(0x658 + 136, 0x6e0)

    def test_missing_and_truncated_rejected(self):
        with self.assertRaises(ValueError):
            validate_edge_feature_state({})
        state = {'edge_feature_state_version': 1,
                 **{name + '_hex': bytes(136).hex() for name in FIELDS}}
        state['edge_features_x_hex'] = bytes(135).hex()
        with self.assertRaises(ValueError):
            validate_edge_feature_state(state)
