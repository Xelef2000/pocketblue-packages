import importlib.machinery
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / 'surface-duo2/input/surface-duo2-input-sleep'
loader = importlib.machinery.SourceFileLoader('input_sleep', str(SOURCE))
spec = importlib.util.spec_from_loader(loader.name, loader)
hook = importlib.util.module_from_spec(spec)
loader.exec_module(hook)


def state_response(args, wanted=(), state='active'):
    if args[0] != 'show':
        return ''
    return '\n\n'.join(f'Id={u}\nActiveState={state if u in wanted else "inactive"}'
                       for u in args[2:])


class SleepTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        for name in ('MARKER', 'STATE', 'SPI', 'DRIVER'):
            patcher = patch.object(hook, name, root / name)
            patcher.start()
            self.addCleanup(patcher.stop)
        hook.SPI.mkdir()
        hook.DRIVER.mkdir()
        (hook.SPI / 'driver').symlink_to(hook.DRIVER)
        (hook.SPI / 'ready').write_text('ready\n')
        self.ctl = Mock(side_effect=lambda *a: state_response(a))
        for name, value in (('ctl', self.ctl), ('identify', Mock())):
            patcher = patch.object(hook, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        clock = patch.object(hook.time, 'clock_gettime', return_value=100.0)
        clock.start()
        self.addCleanup(clock.stop)
        patcher = patch.object(hook.time, 'sleep')
        self.sleep = patcher.start()
        self.addCleanup(patcher.stop)

    def test_disabled_is_noop(self):
        hook.run('pre')
        hook.run('post')
        hook.run('queue-post')
        self.ctl.assert_not_called()

    def test_batch_query_maps_ids_independent_of_output_order(self):
        units = (hook.RUST_WORKERS[0], hook.RUST_WORKERS[1])
        self.ctl.side_effect = None
        self.ctl.return_value = (f'ActiveState=failed\nId={units[1]}\n\n'
                                 f'Id={units[0]}\nActiveState=active')
        self.assertEqual(hook.unit_states(units), {units[0]: 'active', units[1]: 'failed'})
        self.ctl.assert_called_once_with('show', '--property=Id,ActiveState', *units)

    def test_bad_batch_response_never_unbinds(self):
        valid = f'Id={hook.RUST_TARGET}\nActiveState=active'
        for output in ('', valid, valid + '\n\n' + valid,
                       'Id=unexpected.service\nActiveState=active',
                       valid + '\nActiveState=inactive',
                       f'Id={hook.RUST_TARGET}\nActiveState=unknown'):
            with self.subTest(output=output):
                self.ctl.side_effect = None
                self.ctl.return_value = output
                with self.assertRaisesRegex(RuntimeError, 'systemd unit state response'):
                    hook.restore({'units': [hook.RUST_TARGET], 'bound': True})
                self.assertFalse((hook.DRIVER / 'unbind').exists())
                self.assertFalse((hook.DRIVER / 'bind').exists())

    def test_queue_restore_is_nonblocking_and_preserves_state(self):
        hook.STATE.write_text(json.dumps({'units': [hook.WORKERS[0]], 'bound': True}))
        hook.run('queue-post')
        self.ctl.assert_called_once_with('start', '--no-block', 'surface-duo2-input-resume.service')
        self.assertTrue(hook.STATE.exists())
        self.assertFalse((hook.DRIVER / 'bind').exists())

    def test_queue_failure_keeps_recovery_state(self):
        hook.STATE.write_text('{}')
        self.ctl.side_effect = RuntimeError('queue failed')
        with self.assertRaisesRegex(RuntimeError, 'queue failed'):
            hook.run('queue-post')
        self.assertTrue(hook.STATE.exists())

    def test_restore_service_ordering(self):
        unit = (SOURCE.parent / 'surface-duo2-input-resume.service').read_text()
        self.assertIn('After=systemd-suspend.service suspend.target', unit)
        self.assertNotIn('RemainAfterExit=yes', unit)
        dropin = (SOURCE.parent / 'duo2-suspend.conf').read_text()
        self.assertIn('ExecStopPost=/usr/libexec/surface-duo2-input-sleep queue-post', dropin)

    def test_retry_intent(self):
        for value in ('active', 'activating', 'reloading'):
            self.assertTrue(hook.active(value))
        for value in ('inactive', 'failed', 'deactivating'):
            self.assertFalse(hook.active(value))

    def test_roundtrip_only_saved_readers(self):
        hook.MARKER.touch()
        wanted = (hook.WORKERS[0], hook.PROXY)
        self.ctl.side_effect = lambda *a: state_response(a, wanted)
        hook.run('pre')
        self.assertEqual(json.loads(hook.STATE.read_text())['units'], list(wanted))
        hook.run('post')
        self.assertFalse(hook.STATE.exists())
        self.ctl.assert_any_call('start', hook.WORKERS[0])
        self.ctl.assert_any_call('start', hook.PROXY)
        self.assertNotIn(('start', hook.WORKERS[1]), [c.args for c in self.ctl.call_args_list])

    def test_stale_state_blocks_even_without_marker(self):
        hook.STATE.write_text('{}')
        with self.assertRaisesRegex(RuntimeError, 'Unrecovered'):
            hook.run('pre')
        self.ctl.assert_not_called()

    def test_unready_input_blocks_pre_without_stopping_readers(self):
        hook.MARKER.touch()
        (hook.SPI / 'ready').write_text('not ready\n')
        self.ctl.side_effect = lambda *a: state_response(a, (hook.WORKERS[0],))
        with self.assertRaisesRegex(RuntimeError, 'D6 is not ready'):
            hook.run('pre')
        self.assertFalse(hook.STATE.exists())
        self.assertTrue(all(c.args[0] == 'show' for c in self.ctl.call_args_list))
        self.assertFalse((hook.DRIVER / 'unbind').exists())

    def test_rebind_waits_before_binding(self):
        def delay(seconds):
            self.assertEqual(seconds, 5)
            self.assertEqual((hook.DRIVER / 'unbind').read_text(), 'spi0.0\n')
            self.assertFalse((hook.DRIVER / 'bind').exists())
        self.sleep.side_effect = delay
        hook.restore({'units': [hook.TARGET], 'bound': True})
        self.sleep.assert_called_once_with(5)
        self.assertEqual((hook.DRIVER / 'bind').read_text(), 'spi0.0\n')

    def test_unbound_restore_also_waits(self):
        (hook.SPI / 'driver').unlink()
        hook.restore({'units': [hook.TARGET], 'bound': True})
        self.sleep.assert_called_once_with(5)
        self.assertEqual((hook.DRIVER / 'bind').read_text(), 'spi0.0\n')

    def test_suspended_interval_satisfies_reset_delay(self):
        (hook.SPI / 'driver').unlink()
        hook.restore({'units': [hook.RUST_TARGET], 'bound': True,
                      'unbound_boottime': 90.0})
        self.sleep.assert_not_called()
        self.ctl.assert_any_call('start', hook.RUST_TARGET)

    def test_aborted_sleep_waits_only_remaining_interval(self):
        (hook.SPI / 'driver').unlink()
        hook.restore({'units': [hook.RUST_TARGET], 'bound': True,
                      'unbound_boottime': 98.0})
        self.sleep.assert_called_once_with(3.0)

    def test_rebound_controller_invalidates_old_timestamp(self):
        hook.restore({'units': [hook.RUST_TARGET], 'bound': True,
                      'unbound_boottime': 90.0})
        self.sleep.assert_called_once_with(5.0)

    def test_invalid_timestamps_keep_full_delay(self):
        for stamp in (None, True, '90', -1, 101, float('nan'), float('inf')):
            with self.subTest(stamp=stamp):
                self.assertEqual(hook.rebind_wait({'unbound_boottime': stamp}), 5)

    def test_bad_driver_rejected(self):
        (hook.SPI / 'driver').unlink()
        (hook.SPI / 'driver').symlink_to(hook.SPI)
        with self.assertRaisesRegex(RuntimeError, 'Unexpected SPI'):
            hook.binding()

    def test_ready_timeout_retains_state_restores_proxy(self):
        (hook.SPI / 'ready').write_text('not ready')
        hook.STATE.write_text(json.dumps({'units': [hook.WORKERS[0], hook.PROXY], 'bound': True}))
        with self.assertRaisesRegex(RuntimeError, 'did not become ready'):
            hook.run('post')
        self.assertTrue(hook.STATE.exists())
        self.ctl.assert_any_call('start', hook.PROXY)
        self.assertNotIn(('start', hook.WORKERS[0]), [c.args for c in self.ctl.call_args_list])

    def test_pre_stop_failure_rolls_back(self):
        hook.MARKER.touch()
        calls = 0
        def command(*args):
            nonlocal calls
            if args[0] == 'show':
                return state_response(args, (hook.PROXY,))
            if args == ('stop', hook.PROXY):
                calls += 1
                raise RuntimeError('stop failed')
            return ''
        self.ctl.side_effect = command
        with self.assertRaisesRegex(RuntimeError, 'stop failed'):
            hook.run('pre')
        self.assertEqual(calls, 1)
        self.ctl.assert_any_call('start', hook.PROXY)
        self.assertFalse(hook.STATE.exists())

    def test_unknown_unit_rejected(self):
        with self.assertRaisesRegex(RuntimeError, 'Invalid saved'):
            hook.restore({'units': ['gdm.service'], 'bound': True})
        self.ctl.assert_not_called()

    def test_post_failure_can_be_retried_without_new_pre(self):
        state = {'units': [hook.WORKERS[0], hook.PROXY], 'bound': True}
        hook.STATE.write_text(json.dumps(state))
        (hook.SPI / 'ready').write_text('not ready')
        with self.assertRaisesRegex(RuntimeError, 'did not become ready'):
            hook.run('post')
        with self.assertRaisesRegex(RuntimeError, 'Unrecovered'):
            hook.run('pre')
        (hook.SPI / 'ready').write_text('ready')
        hook.run('post')
        self.assertFalse(hook.STATE.exists())
        self.ctl.assert_any_call('start', hook.WORKERS[0])

    def test_worker_start_failure_preserves_state_and_restores_proxy(self):
        hook.STATE.write_text(json.dumps({'units': [hook.WORKERS[0], hook.PROXY], 'bound': True}))
        def command(*args):
            if args == ('start', hook.WORKERS[0]):
                raise RuntimeError('worker failed')
            return state_response(args)
        self.ctl.side_effect = command
        with self.assertRaisesRegex(RuntimeError, 'worker failed'):
            hook.run('post')
        self.assertTrue(hook.STATE.exists())
        self.ctl.assert_any_call('start', hook.PROXY)

    def test_inactive_input_is_not_rebound(self):
        hook.restore({'units': [hook.PROXY], 'bound': True})
        self.ctl.assert_called_once_with('start', hook.PROXY)
        self.assertFalse((hook.DRIVER / 'bind').exists())
        self.sleep.assert_not_called()

    def test_all_workers_restore_in_order_before_target(self):
        hook.restore({'units': [hook.TARGET, *hook.WORKERS, hook.PROXY], 'bound': True})
        starts = [c.args[1] for c in self.ctl.call_args_list if c.args[0] == 'start']
        self.assertEqual(starts, [*hook.WORKERS, hook.TARGET, hook.PROXY])

    def test_failed_rollback_keeps_state(self):
        hook.MARKER.touch()
        def command(*args):
            if args[0] == 'show':
                return state_response(args, (hook.PROXY,))
            raise RuntimeError('service operation failed')
        self.ctl.side_effect = command
        with self.assertRaisesRegex(RuntimeError, 'service operation failed'):
            hook.run('pre')
        self.assertTrue(hook.STATE.exists())

    def test_rust_roundtrip_restores_target_without_original_workers(self):
        hook.MARKER.touch()
        wanted = (*hook.RUST_UNITS, hook.PROXY)
        self.ctl.side_effect = lambda *a: state_response(a, wanted)
        hook.run('pre')
        self.assertEqual(json.loads(hook.STATE.read_text())['units'], list(wanted))
        self.assertEqual((hook.DRIVER / 'unbind').read_text(), 'spi0.0\n')
        hook.run('post')
        starts = [c.args[1] for c in self.ctl.call_args_list if c.args[0] == 'start']
        self.assertEqual(starts, [hook.RUST_TARGET, hook.PROXY])
        self.assertFalse(hook.STATE.exists())

    def test_mixed_readers_rejected_before_stopping_or_unbinding(self):
        hook.MARKER.touch()
        self.ctl.side_effect = lambda *a: state_response(a, hook.UNITS)
        with self.assertRaisesRegex(RuntimeError, 'Mixed'):
            hook.run('pre')
        self.assertFalse(hook.STATE.exists())
        self.assertFalse((hook.DRIVER / 'unbind').exists())
        self.assertTrue(all(c.args[0] == 'show' for c in self.ctl.call_args_list))

    def test_mixed_saved_state_rejected(self):
        with self.assertRaisesRegex(RuntimeError, 'Mixed'):
            hook.restore({'units': [hook.TARGET, hook.RUST_TARGET], 'bound': True})
        self.ctl.assert_not_called()

    def test_rust_partial_workers_restore_pen_before_touch(self):
        hook.restore({'units': list(reversed(hook.RUST_WORKERS)), 'bound': True})
        starts = [c.args[1] for c in self.ctl.call_args_list if c.args[0] == 'start']
        self.assertEqual(starts, list(hook.RUST_WORKERS))

    def test_rust_rebind_failure_preserves_state_and_restores_proxy(self):
        hook.STATE.write_text(json.dumps({'units': [hook.RUST_TARGET, hook.PROXY], 'bound': True}))
        (hook.SPI / 'ready').write_text('not ready')
        with self.assertRaisesRegex(RuntimeError, 'did not become ready'):
            hook.run('post')
        self.assertTrue(hook.STATE.exists())
        self.ctl.assert_any_call('start', hook.PROXY)
        self.assertNotIn(('start', hook.RUST_TARGET), [c.args for c in self.ctl.call_args_list])

    def test_deactivating_readers_stopped_before_rebind(self):
        self.ctl.side_effect = lambda *a: state_response(a, (hook.RUST_WORKERS[1],), 'deactivating')
        def delay(_):
            self.ctl.assert_any_call('stop', hook.RUST_WORKERS[1])
        self.sleep.side_effect = delay
        hook.restore({'units': [hook.RUST_TARGET], 'bound': True})


if __name__ == '__main__':
    unittest.main()
