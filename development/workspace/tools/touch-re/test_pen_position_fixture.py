import copy
import hashlib
import importlib.util
import os
from pathlib import Path
import struct
import unittest


@unittest.skipUnless(os.environ.get('DUO2_STOCK_LIBRARY'), 'private stock library not supplied')
class PositionFixtureTests(unittest.TestCase):
    def test_groups_and_validation_before_mutation(self):
        from pen_position_fixture import seed_position
        from pen_estimator_fixture import FIELDS
        from stock_runtime import SHA256
        spec = importlib.util.spec_from_file_location('init', Path(__file__).with_name('probe-pen-init.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for group in ('all', 'parameters', 'history', 'positions', 'entry', 'estimator', 'warm_history'):
            r, manager, _ = module.initialize(os.environ['DUO2_STOCK_LIBRARY'])
            obj, config = manager + 0x1ce8, r.symbol('PS_CFG_DATA_Zeta')
            state = {'position_elf_address': obj,
                     'coefficient_config_offset': r.read(obj, '<Q')[0] + 604 - config,
                     'vendor_index_hex': struct.pack('<I', 2).hex(),
                     'history_hex': struct.pack('<5dI', *([65535.] * 5), 6383).hex(),
                     'positions_hex': struct.pack('<4d', 1., 2., 3., 4.).hex(),
                     'entry_field_hex': '32'}
            state['estimator_state_version'] = 1
            for name, (_, fmt) in FIELDS.items():
                state[name+'_hex'] = bytes(struct.calcsize(fmt)).hex()
            state['estimator_methods_hex'] = struct.pack('<2I', 2, 3).hex()
            state['estimator_normalizer_history_hex'] = struct.pack('<12d', *range(12)).hex()
            snapshot = {'library_sha256': SHA256, 'tip_offset_state': state,
                        'config_sha256': hashlib.sha256(bytes(r.uc.mem_read(config, 41088))).hexdigest()}
            before = bytes(r.uc.mem_read(obj, 0xe00))
            for field, value in (('history_hex', '00'), ('vendor_index_hex', 'ffffffff'),
                                 ('coefficient_config_offset', -1)):
                bad = copy.deepcopy(snapshot)
                bad['tip_offset_state'][field] = value
                with self.assertRaises((ValueError, struct.error)):
                    seed_position(r, manager, bad, SHA256, group)
                self.assertEqual(bytes(r.uc.mem_read(obj, 0xe00)), before)
            if group in ('estimator', 'warm_history'):
                for field, value in (('estimator_state_version', 2),
                                     ('estimator_methods_hex', 'ffffffff00000000'),
                                     ('estimator_tip_amplitudes_hex', '00')):
                    bad = copy.deepcopy(snapshot)
                    bad['tip_offset_state'][field] = value
                    with self.assertRaises((ValueError, struct.error)):
                        seed_position(r, manager, bad, SHA256, group)
                    self.assertEqual(bytes(r.uc.mem_read(obj, 0xe00)), before)
            seed_position(r, manager, snapshot, SHA256, group)
            for name, off, size, selected in (('history', 0xb30, 44, 'history'),
                                            ('positions', 0x9e0, 32, 'positions'),
                                            ('entry_field', 0x93c, 1, 'entry'),
                                            ('vendor_index', 8, 4, 'parameters')):
                selected_group = group in ('all', selected) or (group == 'warm_history' and selected != 'parameters')
                expected = bytes.fromhex(state[name + '_hex']) if selected_group else before[off:off+size]
                self.assertEqual(bytes(r.uc.mem_read(obj+off, size)), expected)
            if group == 'estimator':
                expected = bytearray(before)
                for name, (offset, fmt) in FIELDS.items():
                    expected[offset:offset+struct.calcsize(fmt)] = bytes.fromhex(state[name+'_hex'])
                self.assertEqual(bytes(r.uc.mem_read(obj, 0xe00)), bytes(expected))
            if group == 'warm_history':
                expected = bytearray(before)
                for offset, data in ((0x30, bytes.fromhex(state['estimator_ring_history_hex'])),
                                     (0xb30, bytes.fromhex(state['history_hex'])),
                                     (0x9e0, bytes.fromhex(state['positions_hex'])),
                                     (0x93c, bytes.fromhex(state['entry_field_hex']))):
                    expected[offset:offset+len(data)] = data
                self.assertEqual(bytes(r.uc.mem_read(obj, 0xe00)), bytes(expected))
