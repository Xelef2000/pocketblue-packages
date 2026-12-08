import copy
import unittest

from compare_prediction_features import compare_features


class PredictionFeaturesTests(unittest.TestCase):
    def setUp(self):
        self.model = dict(stage='position_model', object=1, counter=7, model=4,
                          method=7, timestamp_ns=100)
        self.feature = dict(stage='position_features_x', object=1, model=4,
                            method=7, timestamp_ns=110, **{f'f{i}': i for i in range(25)})
        self.live = [self.model, self.feature,
                     dict(self.feature, stage='position_features_y')]
        self.events = [dict(timestamp_ns=100,
            stage_inputs=[dict(stage='PerformXgBoostPrediction', counter=7, model=4, method=7)],
            prediction_features=[dict(model=4, method=7, x=list(range(25)), y=list(range(25)))])]

    def test_exact_and_changed(self):
        self.assertEqual(compare_features(self.live, self.events)['counts']['exact'], 2)
        self.feature['f2'] = 999
        result = compare_features(self.live, self.events)
        self.assertEqual(result['differences'][0]['differences'], {'2': {'live': 999, 'replay': 2}})

    def test_ambiguous_and_unpaired(self):
        result = compare_features(self.live + [self.feature], self.events)
        self.assertEqual(result['counts']['unresolved'], 1)
        with self.assertRaises(ValueError):
            compare_features(self.live[1:], self.events)
        bad = copy.deepcopy(self.events)
        bad[0]['prediction_features'][0]['model'] = 2
        with self.assertRaises(ValueError):
            compare_features(self.live, bad)
