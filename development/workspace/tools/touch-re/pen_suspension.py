"""Retain unresolved pen windows until a later report resolves their type.

Reports expose mutable ``window`` and ``category`` integers. Returned lists share
report objects: the outbound chain intentionally still includes the pending tail.
The outbound consumer must stop at an unresolved window (type 2).
"""


class SuspensionManager:
    def __init__(self, pending=()):
        self.pending = list(pending)

    def update(self, incoming):
        incoming = list(incoming)
        if not incoming:
            return [], None
        old_count = len(self.pending)
        reports = self.pending + incoming
        start = None
        first_pending_incoming = None
        for i, report in enumerate(reports):
            if i == old_count and start is not None:
                first_pending_incoming = report
            if report.category == 0 and report.window == 2:
                report.window = 1
            if report.category != 0 and report.window == 2:
                if start is None:
                    start = i
                    if i >= old_count:
                        first_pending_incoming = report
            elif start is not None:
                for previous in reports[start:i]:
                    previous.window = report.window
                start = None
                first_pending_incoming = None
        self.pending = [] if start is None else reports[start:]
        return (reports if reports[0].window != 2 else []), first_pending_incoming
