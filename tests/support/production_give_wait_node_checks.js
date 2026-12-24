// "누구에게 줄까요?" 창에서 받을 사람 목록 답이 아직 안 온 때를 본다. production_multi_holder_node_checks.js 를 그대로 돌리되 두 가지만 바꾼다.
//   want.hang     — 이 주소로 시작하는 읽기는 끝까지 답이 안 온다.
//   want.elapsed  — 흐른 시간(ms). 이보다 뒤에 울릴 시계는 {do:'timers'} 에서도 울리지 않는다.
// 인자(argv[2] 화면 · argv[3] want)와 결과 꼴은 원래 파일과 같다. tests/domains/test_production_give_holder_screen_1128.py 가 부른다.
'use strict';
const vm = require('vm');

const want = JSON.parse(process.argv[3]);
const create = vm.createContext;
vm.createContext = (ctx) => {
  const later = ctx.setTimeout;
  const ask = ctx.fetch;
  ctx.setTimeout = (f, ms) => ((ms || 0) <= want.elapsed ? later(f, ms) : 0);
  ctx.fetch = (url, opts) => (String(url).indexOf(want.hang) === 0 ? new Promise(() => {}) : ask(url, opts));
  return create.call(vm, ctx);
};
require('./production_multi_holder_node_checks.js');
