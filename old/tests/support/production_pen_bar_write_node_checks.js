// 펜을 뗄 때마다 쓰는 줄 단추에 무엇을 다시 쓰는지 세는 껍데기 — 일은 production_pen_node_checks.js 가 그대로 하고, 인자도 같다.
// tests/domains/test_production_pen_input_1129.py 가 부른다. 마지막 모습에 bar_writes 를 더한다: 쓰는 층에 펜이 닿은 'down' 표시 사이에
// 쓰는 줄 단추(단추 · 도구 · 색)의 글 · 잠김 · 눌림이 쓰인 차례.
'use strict';
const vm = require('vm');

const log = [];
function watch(el) {
  const name = ['data-pp-pen', 'data-pp-tool', 'data-pp-color'].map((k) => el.getAttribute(k)).find((v) => v !== null);
  ['textContent', 'disabled'].forEach((prop) => {
    const own = Object.getOwnPropertyDescriptor(el, prop);
    let plain = own.value;
    Object.defineProperty(el, prop, { get() { return own.get ? own.get.call(el) : plain; },
      set(v) { log.push(name + ' ' + prop); if (own.set) { own.set.call(el, v); } else { plain = v; } } });
  });
  const set = el.setAttribute;
  el.setAttribute = function (k, v) { log.push(name + ' ' + k); set.call(el, k, v); };
}
const createContext = vm.createContext;
vm.createContext = (ctx) => {
  const body = ctx.document.body;
  body.querySelectorAll('[data-pp-pen], [data-pp-tool], [data-pp-color]').forEach(watch);
  body.querySelector('[data-pp-v-zoom]').addEventListener('pointerdown', () => log.push('down'));
  return createContext(ctx);
};
const write = process.stdout.write.bind(process.stdout);
process.stdout.write = (text) => {
  const got = JSON.parse(text);
  got.out[got.out.length - 1].bar_writes = log;
  return write(JSON.stringify(got));
};
require('./production_pen_node_checks.js');
