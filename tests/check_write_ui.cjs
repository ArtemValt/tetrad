// Exercise the real form handler without a browser or new dependencies.
const { readFileSync } = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const nodes = Object.fromEntries(['task-title', 'task-priority', 'task-course', 'title-error', 'drawer-error'].map(id => [id, {value: '', setAttribute() {}, focus() {}}]));
const context = vm.createContext({document: {getElementById: id => nodes[id]}, Intl, crypto: require('node:crypto').webcrypto, assert});
const source = readFileSync('planner/static/app.js', 'utf8').split('$("board-nav").onclick')[0];
vm.runInContext(source + `
const calls = [];
persist = (path, method, data) => calls.push({path, method, data});
state.mode = 'create';
$('task-title').value = 'Test'; $('task-priority').value = 'normal'; $('task-course').value = '1';
saveTask({preventDefault() {}});
saveTask({preventDefault() {}});
assert.equal(calls.length, 2);
assert.equal(calls[0].data.request_id, calls[1].data.request_id);
$('task-title').value = 'Different';
saveTask({preventDefault() {}});
assert.equal(calls.length, 2);
assert.ok($('drawer-error').textContent);
state.mode = 'edit'; state.task = {id: 4, version: 7};
saveTask({preventDefault() {}});
assert.equal(calls[2].data.version, 7);
assert.equal($('task-title').value, 'Different');
`, context);
console.log('UI: stable retry key, changed retry blocked, edit version supplied; passed');
