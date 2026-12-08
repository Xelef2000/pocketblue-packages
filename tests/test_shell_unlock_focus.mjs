// Tests actual extracted methods with modeled callback ordering, not GObject.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const text = readFileSync(process.argv[2], 'utf8');
const source = text.slice(text.indexOf('export const UnlockDialog ='));
const stage = {key_focus: null};
const context = vm.createContext({
    global: {stage},
    Clutter: {AnimationMode: {EASE_OUT_CUBIC: 1}},
    St: {ThemeContext: {get_for_stage() { return {scaleFactor: 1}; }}},
    FADE_OUT_SCALE: 0.3, FADE_OUT_TRANSLATION: 200,
});
function method(name) {
    const match = source.match(new RegExp(`^    ${name}\\([^\\n]*\\) \\{[\\s\\S]*?^    \\}`, 'm'));
    assert(match, name);
    return vm.runInContext(`({${match[0]}}).${name}`, context);
}
const names = ['_maybeDestroyAuthPrompt', '_setTransitionProgress', '_swipeEnd', '_onDestroy'];

function fixture() {
    const state = {focusGrabs: 0, authDestroyed: 0, eases: 0, cancelled: 0, disposed: false};
    const actor = () => new Proxy({contains() { return false; }, set() {}}, {
        set(target, key, value) {
            assert(!state.disposed, `writing disposed child ${String(key)}`);
            target[key] = value;
            return true;
        },
    });
    const dialog = {
        _destroying: false,
        _clock: actor(), _promptBox: actor(), _otherUserButton: actor(),
        _authPrompt: {contains() { return false; }, destroy() { state.authDestroyed++; }},
        _idleWatchId: 0,
        _gdmClient: {},
        grab_key_focus() { state.focusGrabs++; stage.key_focus = this; },
        popModal() {},
    };
    for (const name of names) dialog[name] = method(name);
    dialog._adjustment = {
        remove_transition(name) { assert.equal(name, 'value'); state.cancelled++; },
        ease(value, options) {
            state.eases++;
            dialog._setTransitionProgress(value);
            state.completion = options.onComplete;
        },
    };
    return {dialog, state};
}

// Normal swipe-to-clock still animates, destroys the prompt and restores focus.
{
    const {dialog, state} = fixture();
    stage.key_focus = null;
    dialog._swipeEnd(null, 100, 0);
    assert.equal(state.eases, 1);
    state.completion();
    assert.equal(state.authDestroyed, 1);
    assert.equal(stage.key_focus, dialog);
}

// Native action teardown may cancel a swipe after destroy handlers and children.
{
    const {dialog, state} = fixture();
    stage.key_focus = null;
    dialog._onDestroy();
    state.disposed = true;
    dialog._swipeEnd(null, 0, 0);
    dialog._setTransitionProgress(0);
    assert.equal(state.eases, 0);
    assert.equal(state.focusGrabs, 0);
    assert.equal(stage.key_focus, null);
    assert.equal(state.cancelled, 1);
}

// A completion queued while alive must not reacquire focus after destruction.
{
    const {dialog, state} = fixture();
    stage.key_focus = null;
    dialog._swipeEnd(null, 100, 0);
    const completion = state.completion;
    dialog._onDestroy();
    state.disposed = true;
    completion();
    assert.equal(state.focusGrabs, 0);
    assert.equal(state.authDestroyed, 0);
    assert.equal(stage.key_focus, null);
}

// Reentrant cancellation from modal teardown must see the guard already set.
{
    const {dialog, state} = fixture();
    dialog.popModal = () => dialog._swipeEnd(null, 0, 0);
    dialog._onDestroy();
    assert.equal(state.eases, 0);
}
console.log('PASS: normal swipe, late cancellation, queued completion, reentrant teardown');
