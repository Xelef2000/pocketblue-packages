import unittest
from touch_components import ComponentScan


def make_scan(**updates):
    args=dict(heat=bytes(36),heat_stride=6,parent_labels=bytes(36),parent_roots=bytes(256),
        label_width=6,label_height=6,origin=(0,0),bounds=(2,2,3,3),target=0,baseline=0.,
        signal_table=(1.,)*256,threshold=.5,encoding_offset=0.,encoding_step=1.,
        moment_step=0.,moment_floor=0.,diagonals=True,
        vectors=((-1,-1,0,1),(0,-1,-1,-1),(1,1,0,-1),(0,1,1,1)),max_blobs=16,pair_capacity=16)
    args.update(updates)
    return ComponentScan(**args)


class ComponentTests(unittest.TestCase):
    def test_connected_patch_owned_storage_and_finalization(self):
        scan=make_scan()
        self.assertEqual(scan.run(),0)
        self.assertEqual(scan.visited,4)
        self.assertEqual(len(scan.components),1)
        blob=scan.components[0]
        self.assertEqual((blob.count,blob.bounds),(4,(2,2,3,3)))
        self.assertEqual(blob.moments,(4.,4.,10.,10.,4.,4.,10.,10.))
        scan.finalize(signal_threshold=2.)
        self.assertEqual((scan.active_count,blob.state,scan.roots[1]),(1,1,1))
        with self.assertRaises(ValueError):scan.run()
        with self.assertRaises(ValueError):scan.finalize(signal_threshold=0.)

    def test_ineligible_small_blob_and_invalid_bounds(self):
        scan=make_scan(bounds=(2,2,2,2))
        self.assertEqual(scan.run(),0)
        scan.finalize(signal_threshold=1.)
        self.assertEqual((scan.active_count,scan.components[0].label),(0,0))
        with self.assertRaises(ValueError):make_scan(pair_capacity=0)
        with self.assertRaises(ValueError):make_scan(signal_table=(1.,))
        with self.assertRaises(ValueError):make_scan(bounds=(2,2,6,6)).run()

    def test_single_column_neighbor_alias_stays_in_storage(self):
        scan=make_scan(bounds=(2,2,2,4),origin=(2,2),label_width=1,label_height=4)
        self.assertEqual(scan.run(),0)
        self.assertEqual(scan.components[0].count,3)
        self.assertEqual(scan.labels,bytes([1,1,1,0]))
