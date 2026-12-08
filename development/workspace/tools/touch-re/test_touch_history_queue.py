"""Repeat whole-function oracle cases with independent queue writes enabled."""
import test_touch_history_preparation


class HistoryQueueOracleTests(test_touch_history_preparation.HistoryPreparationOracleTests):
    queue_replacement = True


class HistoryQueueNativeMathOracleTests(HistoryQueueOracleTests):
    queue_only = True
