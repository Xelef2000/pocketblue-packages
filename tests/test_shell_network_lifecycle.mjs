// Exercise the actual menu methods with a small signal model, not a GNOME session.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const text = readFileSync(process.argv[2], 'utf8');
const source = text.slice(text.indexOf('const NMDeviceItem ='));
let updates = 0;
const context = vm.createContext({
    GObject: {BindingFlags: {SYNC_CREATE: 1}},
    NMDeviceConnectionItem: class {
        connectObject() {}
        updateForConnection() { updates++; }
        destroy() { this.destroyed = true; }
    },
});
function method(name) {
    const match = source.match(new RegExp(`^    ${name}\\([^\\n]*\\) \\{[\\s\\S]*?^    \\}`, 'm'));
    assert(match, name);
    return vm.runInContext(`({${match[0]}}).${name}`, context);
}
const handlers = new Map();
const connection = {
    connectObject(signal, callback, owner) {
        assert.equal(signal, 'changed');
        const list = handlers.get(owner) ?? [];
        list.push(callback);
        handlers.set(owner, list);
    },
    disconnectObject(owner) { handlers.delete(owner); },
    emit() {
        for (const list of handlers.values())
            for (const fn of [...list]) fn(connection);
    },
};
const menu = {
    _connectionItems: new Map(),
    _itemSorter: {upsert() { return 0; }, delete() {}},
    section: {addMenuItem() {}},
    bind_property() {}, _sync() {}, _resortItem() {},
};
for (const name of ['_addConnection', '_removeConnection', '_onConnectionChanged'])
    menu[name] = method(name);

menu._addConnection(connection);
menu._addConnection(connection); // no duplicate subscription
connection.emit();
assert.equal(updates, 1);
const queuedCallback = handlers.get(menu)[0];
const item = menu._connectionItems.get(connection);
menu._removeConnection(connection);
assert(item.destroyed);
assert(!handlers.has(menu), 'removed connection must release its change callback');
assert.doesNotThrow(() => connection.emit());
assert.doesNotThrow(() => queuedCallback(connection), 'late callback must tolerate absent item');
menu._removeConnection(connection); // idempotent
menu._addConnection(connection);
connection.emit();
assert.equal(updates, 2, 're-adding must not accumulate callbacks');
console.log('Network connection lifecycle regression passed');
