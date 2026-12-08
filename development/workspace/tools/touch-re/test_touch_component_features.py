import unittest
from touch_component_features import topography_features


class ComponentFeaturesTests(unittest.TestCase):
    def test_capacity_failure_preserves_unwritten_levels(self):
        initial=((9,8),(7,6),(5,4))
        result=topography_features(levels=(0.,.1,.2),initial_features=initial,
            vectors=((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1)),
            heat=bytes(36),heat_stride=6,parent_labels=bytes((x+y)%2 for y in range(6) for x in range(6)),
            parent_roots=bytes(range(256)),bounds=(2,2,4,4),target=1,signal_table=(1.,)*256,
            threshold=.5,signal_threshold=.5,encoding_offset=0.,encoding_step=1.,
            moment_step=0.,moment_floor=0.,diagonals=False,max_blobs=1,pair_capacity=8)
        self.assertEqual(result.features,initial)
        self.assertEqual(result.completed_levels,0)
        self.assertEqual(result.scan_error,0xffffffff)
