// Focused teardown regression; not a full GObject/Clutter integration test.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(process.argv[2], 'utf8');
const dialogSource = source.slice(source.indexOf('export const UnlockDialog ='));
const match = dialogSource.match(/^    _onDestroy\(\) \{[\s\S]*?^    \}/m);
assert(match);
const destroy = vm.runInNewContext(`({${match[0]}})._onDestroy`);

for (const hasIdleWatch of [true, false]) {
    const calls = [];
    let swipeConnected = true;
    let adjustmentConnected = true;
    let transitionActive = true;
    const cancelSwipe = () => {
        // Mirrors popModal -> pan cancel -> tracker end -> _swipeEnd.
        assert.equal(swipeConnected, false,
            'swipe cancellation must not call a destroyed dialog');
    };
    const dialog = {
        _swipeTracker: {
            disconnectObject(owner) {
                assert.equal(owner, dialog);
                swipeConnected = false;
                calls.push('disconnect-swipe');
            },
            destroy() { cancelSwipe(); calls.push('destroy-tracker'); },
        },
        _adjustment: {
            disconnectObject(owner) {
                assert.equal(owner, dialog);
                adjustmentConnected = false;
                calls.push('disconnect-adjustment');
            },
            remove_transition(name) {
                assert.equal(name, 'value');
                assert.equal(adjustmentConnected, false);
                transitionActive = false;
                calls.push('cancel-transition');
            },
        },
        popModal() {
            cancelSwipe();
            assert.equal(transitionActive, false);
            calls.push('pop-modal');
        },
        _idleWatchId: hasIdleWatch ? 42 : 0,
        _idleMonitor: {remove_watch(id) { assert.equal(id, 42); }},
        _gdmClient: {},
    };
    destroy.call(dialog);
    assert.deepEqual(calls, ['disconnect-swipe', 'disconnect-adjustment',
        'cancel-transition', 'destroy-tracker', 'pop-modal']);
    assert.equal(dialog._idleWatchId, 0);
    assert.equal(dialog._gdmClient, undefined);
}

// Ensure the corresponding connections are owned, not plain connect() calls
// that disconnectObject() cannot remove.
assert.match(dialogSource, /this\._swipeTracker\.connectObject\(/);
assert.match(dialogSource, /this\._adjustment\.connectObject\('notify::value'/);
assert.match(dialogSource, /this\._lockdownSettings\.connectObject\(/);
assert.doesNotMatch(dialogSource, /this\._swipeTracker\.connect\(/);
console.log('PASS: disconnect callbacks and cancel transition before gesture/grab teardown');
