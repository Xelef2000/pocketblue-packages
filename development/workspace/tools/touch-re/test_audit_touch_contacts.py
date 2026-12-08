import unittest
from audit_touch_contacts import audit


class ContactAuditTests(unittest.TestCase):
    def test_inherited_multi_then_fresh(self):
        rows = [dict(kind='metadata', mono_ns=100, abs={'47': [0]},
                     slots={'57': [4, -1], '55': [0, 0]})]
        def event(t, code, value, typ=3):
            rows.append(dict(kind='event', type=typ, code=code, value=value, kernel_mono_ns=t))
        event(101, 47, 1)
        event(101, 57, 5)
        event(101, 0, 0, 0)
        event(102, 57, -1)
        event(102, 47, 0)
        event(102, 57, -1)
        event(102, 0, 0, 0)
        event(110, 57, 6)
        event(110, 0, 0, 0)
        event(120, 57, -1)
        event(120, 0, 0, 0)
        result = audit(rows)
        self.assertEqual(result['contact_spans'], [
            dict(start_ns=0, end_ns=2, inherited=True, max_contacts=2, complete=True),
            dict(start_ns=10, end_ns=20, inherited=False, max_contacts=1, complete=True)])

    def test_loss_rejected(self):
        with self.assertRaises(ValueError):
            audit([dict(kind='metadata', mono_ns=0, abs={'47': [0]}, slots={'57': [-1]}),
                   dict(kind='event', type=0, code=3, value=0, kernel_mono_ns=1)])
