// Exercise the installed getter reached by the base-class constructor.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const text = readFileSync(process.argv[2], 'utf8');
const source = text.slice(text.indexOf('const NMModemDeviceItem ='));
const getter = source.match(/^    get icon_name\(\) \{[\s\S]*?^    \}/m);
const signal = text.match(/^function signalToIcon\(value\) \{[\s\S]*?^\}/m);
assert(getter && signal);
const context = vm.createContext({NM: {ActiveConnectionState: {ACTIVATING: 1, ACTIVATED: 2}}});
vm.runInContext(signal[0], context);
const icon = vm.runInContext(`Object.getOwnPropertyDescriptor({${getter[0]}}, 'icon_name').get`, context);
assert.equal(icon.call({state: 2}), 'network-cellular-signal-none-symbolic');
assert.equal(icon.call({state: 2, _mobileDevice: null}), 'network-cellular-signal-none-symbolic');
for (const [quality, level] of [[0, 'none'], [30, 'weak'], [45, 'ok'], [70, 'good'], [90, 'excellent']])
    assert.equal(icon.call({state: 2, _mobileDevice: {signal_quality: quality}}), `network-cellular-signal-${level}-symbolic`);
assert.equal(icon.call({state: 1}), 'network-cellular-acquiring-symbolic');
assert.equal(icon.call({state: 0}), 'network-cellular-disabled-symbolic');
assert.equal(icon.call({state: 0, _activeConnection: {}}), 'network-cellular-signal-none-symbolic');
console.log('Modem initialization regression passed');
