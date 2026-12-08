import copy
import unittest
from verify_alpha_replay import EDGE_COMPONENTS, SIGNAL_COMPONENTS, POWER_SIGNAL_COMPONENTS, INTERPOLATION_COMPONENTS, PEN_CORE_COMPONENTS, PEN_PIPELINE_COMPONENTS, PEN_COMPOSED_COMPONENTS, STAGES, verify


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.base = dict(failure=None, stop_reason='end_of_capture',
                         processing_enabled=True, frames=[{'test': 1}],
                         library_sha256='library', capture_sha256='capture',
                         descriptor_sha256='descriptor', acosf_libm_sha256='libm',
                         project_model_initialization=True, speed_history_initialization=True,
                         experimental_panel_offsets=[0, 0], summary={'processed_windows': 1},
                         reference_alpha_substitution=None)
        self.candidate = copy.deepcopy(self.base)
        self.candidate['reference_alpha_substitution'] = {'calls': 1}

    def test_matched_pair(self):
        self.assertEqual(verify(self.base, self.candidate)['reference_calls'], 1)

    def test_diagnostic_reset_rejected(self):
        self.candidate['diagnostic_lift_reset'] = {'gap_ms': 500}
        with self.assertRaises(ValueError):
            verify(self.base, self.candidate)

    def test_diagnostic_voltage_rejected(self):
        self.candidate['diagnostic_voltage_seed'] = {'applications': 1}
        with self.assertRaises(ValueError):
            verify(self.base, self.candidate)

    def test_captured_voltage_must_match_and_apply(self):
        self.candidate['captured_voltage_seed'] = {'applications': 1, 'snapshot_sha256': 'a'}
        with self.assertRaises(ValueError):
            verify(self.base, self.candidate)
        self.base['captured_voltage_seed'] = copy.deepcopy(self.candidate['captured_voltage_seed'])
        self.assertEqual(verify(self.base, self.candidate)['reference_calls'], 1)
        for result in (self.base, self.candidate):
            result['captured_voltage_seed']['applications'] = 0
        with self.assertRaises(ValueError):
            verify(self.base, self.candidate)

    def test_control_report_policy_must_match(self):
        self.candidate['pen_control_reports_enabled'] = True
        with self.assertRaises(ValueError):
            verify(self.base, self.candidate)
        self.base['pen_control_reports_enabled'] = True
        self.assertEqual(verify(self.base, self.candidate)['reference_calls'], 1)

    def test_report39_policy_must_match(self):
        self.candidate['pen_recontact_reports_enabled'] = True
        with self.assertRaises(ValueError):
            verify(self.base, self.candidate)
        self.base['pen_recontact_reports_enabled'] = True
        self.assertEqual(verify(self.base, self.candidate)['reference_calls'], 1)

    def test_explicit_larger_stages_and_no_mixed_substitution(self):
        for stage in (name for name in STAGES if name != 'alpha'):
            changed = copy.deepcopy(self.candidate)
            changed['reference_alpha_substitution'] = None
            changed['reference_' + stage + '_substitution'] = {'calls': 2}
            expected_calls = 2
            if stage in ('edge_pipeline', 'edge_sampling_pipeline', 'signal_pipeline', 'power_signal_pipeline'):
                names = (POWER_SIGNAL_COMPONENTS if stage == 'power_signal_pipeline' else
                         SIGNAL_COMPONENTS if stage == 'signal_pipeline' else
                         EDGE_COMPONENTS + (('edge_samples',) if stage == 'edge_sampling_pipeline' else ()))
                expected_calls = len(names)*2
                changed['reference_' + stage + '_substitution'] = {
                    'calls': expected_calls,
                    'components': {name: {'calls': 2} for name in names}}
            if stage in ('pen_core', 'pen_pipeline', 'pen_composed'):
                names = {'pen_core': PEN_CORE_COMPONENTS, 'pen_pipeline': PEN_PIPELINE_COMPONENTS, 'pen_composed': PEN_COMPOSED_COMPONENTS}[stage]
                expected_calls = len(names)
                changed['reference_' + stage + '_substitution'] = {
                    'calls': expected_calls,
                    'components': {name: {'calls': 1} for name in names}}
            if stage == 'smoothing_suspension':
                expected_calls = 2
                changed['reference_smoothing_suspension_substitution'] = {
                    'calls': 2, 'components': {'smoothing': {'calls': 1}, 'suspension': {'calls': 1}}}
            if stage == 'interpolation_stages':
                expected_calls = len(INTERPOLATION_COMPONENTS)
                changed['reference_interpolation_stages_substitution'] = {
                    'calls': expected_calls,
                    'components': {name: {'calls': 1} for name in INTERPOLATION_COMPONENTS}}
            self.assertEqual(verify(self.base, changed, stage)['reference_calls'], expected_calls)
            with self.assertRaises(ValueError):
                verify(self.base, changed)
            changed['reference_alpha_substitution'] = {'calls': 1}
            with self.assertRaises(ValueError):
                verify(self.base, changed, stage)

    def test_composition_requires_all_components(self):
        changed = copy.deepcopy(self.base)
        changed['reference_edge_pipeline_substitution'] = {'calls': 4,
            'components': {name: {'calls': 1} for name in EDGE_COMPONENTS}}
        self.assertEqual(verify(self.base, changed, 'edge_pipeline')['reference_calls'], 4)
        changed['reference_edge_pipeline_substitution']['components']['edge_gate']['calls'] = 0
        with self.assertRaises(ValueError):
            verify(self.base, changed, 'edge_pipeline')
        changed['reference_edge_pipeline_substitution']['components'].pop('edge_gate')
        with self.assertRaises(ValueError):
            verify(self.base, changed, 'edge_pipeline')

    def test_power_composition_rejects_nested_or_unexecuted_stage(self):
        changed = copy.deepcopy(self.base)
        stats = {'calls': len(POWER_SIGNAL_COMPONENTS),
                 'components': {name: {'calls': 1} for name in POWER_SIGNAL_COMPONENTS}}
        changed['reference_power_signal_pipeline_substitution'] = stats
        verify(self.base, changed, 'power_signal_pipeline')
        stats['components']['dft_window'] = {'calls': 1}
        with self.assertRaises(ValueError):
            verify(self.base, changed, 'power_signal_pipeline')
        del stats['components']['dft_window']
        stats['components']['power_assembly']['calls'] = 0
        stats['calls'] -= 1
        with self.assertRaises(ValueError):
            verify(self.base, changed, 'power_signal_pipeline')

    def test_rejects_incomplete_or_unmatched_runs(self):
        for key, value in [('failure', 'error'), ('stop_reason', 'limit'),
                           ('processing_enabled', False), ('frames', []),
                           ('speed_history_initialization', False),
                           ('tracking_feedback_enabled', True),
                           ('recent_pens_seed_sha256', 'other'),
                           ('stock_pow_oracle', {'calls': 1}),
                           ('partial_position_seed', {'group': 'all'}),
                           ('heap_capacity_mib', 64),
                           ('capture_sha256', 'other'), ('summary', {}),
                           ('reference_alpha_substitution', {'calls': 0})]:
            with self.subTest(key=key):
                changed = copy.deepcopy(self.candidate)
                changed[key] = value
                with self.assertRaises(ValueError):
                    verify(self.base, changed)

    def test_rejects_changed_frames_and_substituted_baseline(self):
        changed = copy.deepcopy(self.candidate)
        changed['frames'][0]['test'] = 2
        with self.assertRaises(ValueError):
            verify(self.base, changed)
        with self.assertRaises(ValueError):
            verify(self.candidate, self.candidate)

    def test_pen_core_reports_partial_coverage_and_rejects_bad_counts(self):
        changed = copy.deepcopy(self.base)
        stats = {'calls': 1, 'components': {name: {'calls': 0} for name in PEN_CORE_COMPONENTS}}
        stats['components']['interpolation_flow']['calls'] = 1
        changed['reference_pen_core_substitution'] = stats
        result = verify(self.base, changed, 'pen_core')
        self.assertEqual(result['executed_components'], ['interpolation_flow'])
        self.assertEqual(len(result['unexercised_components']), len(PEN_CORE_COMPONENTS)-1)
        for invalid in (-1, True, 1.0):
            stats['components']['interpolation_flow']['calls'] = invalid
            with self.assertRaises(ValueError):
                verify(self.base, changed, 'pen_core')
        stats['components']['interpolation_flow']['calls'] = 2
        with self.assertRaises(ValueError):
            verify(self.base, changed, 'pen_core')
