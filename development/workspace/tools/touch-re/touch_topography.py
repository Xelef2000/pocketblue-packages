"""Multi-threshold segmentation orchestration with explicit error semantics."""


def run_levels(thresholds, reset, scan, merge, record):
    for index, threshold in enumerate(thresholds):
        reset(threshold)
        # Native aborts on scan failure but reports success; preserve this
        # observable behavior rather than masking it with a different policy.
        if scan():
            return 0
        status = merge()
        if status:
            return status
        record(index)
    return 0
