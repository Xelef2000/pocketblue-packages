// Focused mock regression tests against an extracted/patched keyboard.js.
// These do not simulate Mutter, GObject disposal, or a complete Shell session.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const source = readFileSync(process.argv[2], 'utf8');
const managerSource = source.slice(source.indexOf('export class KeyboardManager'));
const keyboardSource = source.slice(source.indexOf('export const Keyboard ='));
const callbacks = new Map();
let nextId = 1;
const removedTimers = [];
const box = {
    connect(_signal, callback) { const id = nextId++; callbacks.set(id, callback); return id; },
    disconnect(id) { assert(callbacks.delete(id)); },
    contains(actor) { assert(actor); return actor.inside ?? false; },
    remove_child() {}, hide() {},
};
const context = vm.createContext({
    Main: {layoutManager: {keyboardBox: box, untrackChrome() {}}},
    Clutter: {InputDeviceType: {TOUCHSCREEN_DEVICE: 1, KEYBOARD_DEVICE: 2}},
    GLib: {source_remove(id) { removedTimers.push(id); }},
    global: {stage: {get_event_actor(event) { return event.actor; }}},
});
function method(text, name) {
    const match = text.match(new RegExp(`^    ${name}\\([^\\n]*\\) \\{[\\s\\S]*?^    \\}`, 'm'));
    assert(match, `method ${name} exists`);
    return vm.runInContext(`({${match[0]}}).${name}`, context);
}

const maybeHandleEvent = method(managerSource, 'maybeHandleEvent');
assert.equal(maybeHandleEvent.call({_keyboard: {}}, {actor: null}), false);
assert.equal(maybeHandleEvent.call({_keyboard: null}, {actor: null}), false);
assert.equal(maybeHandleEvent.call({_keyboard: {}}, {actor: {inside: false}}), false);
const delivery = [];
assert.equal(maybeHandleEvent.call({_keyboard: {}}, {
    actor: {inside: true, event(_event, capture) { delivery.push(capture); }},
}), true);
assert.deepEqual(delivery, [true, false]);

// Exercise the actual last-device-changed callback, then make device access
// fail as it would after removal: later OSK policy must use only its type.
const start = managerSource.indexOf("global.backend.connect('last-device-changed', ");
assert(start >= 0);
const callbackText = managerSource.slice(start).split("global.backend.connect('last-device-changed', ")[1].split('\n        });')[0] + '\n        }';
const callback = vm.runInContext(`(function () { return ${callbackText}; })`, context);
let disposed = false;
const device = {get_device_type() { assert(!disposed); return 1; }};
const manager = {_lastDeviceType: null, _syncEnabled() {}};
const handler = callback.call(manager);
handler(null, device);
disposed = true;
assert.equal(method(managerSource, '_lastDeviceIsTouchscreen').call(manager), true);
handler(null, null);
handler(null, {get_device_type() { return 2; }});
assert.equal(manager._lastDeviceType, 1);

const keyboard = {
    height: 100, translation_y: 0,
    _keyboardHeightNotifyId: 0,
    _keyboardRestingId: 123,
    _clearShowIdle() {},
    _keyboardController: {setOskCompletion() {}, destroy() {}},
    _disconnectKeyboardHeightNotify: method(keyboardSource, '_disconnectKeyboardHeightNotify'),
    _clearKeyboardRestTimer: method(keyboardSource, '_clearKeyboardRestTimer'),
};
const showComplete = method(keyboardSource, '_animateShowComplete');
showComplete.call(keyboard);
showComplete.call(keyboard);
assert.equal(callbacks.size, 1, 'repeated show cannot leak height callbacks');
for (const fn of callbacks.values()) fn();
assert.equal(keyboard.translation_y, -100);
method(keyboardSource, '_onDestroy').call(keyboard);
assert.equal(callbacks.size, 0, 'destroy disconnects height callback');
assert.equal(keyboard._keyboardHeightNotifyId, 0);
assert.equal(keyboard._keyboardRestingId, 0);
assert.deepEqual(removedTimers, [123]);
keyboard._disconnectKeyboardHeightNotify();
assert.equal(callbacks.size, 0, 'cleanup is idempotent');
console.log('PASS: null actor, event delivery, cached device type, callback lifetime, timer cleanup');
