"""도면 마법사 화면에서 시간에 기대어 달라지는 것을 멈추는 글. `drawing_wizard_desk.py` 가 문서가 뜨기 전에 넣는다."""
from __future__ import annotations

#: 자동 저장이 도는 간격. 화면 코드가 이 간격으로 걸어 둔 일만 붙잡아 두었다가 장면이 시킬 때 한다.
AUTOSAVE_MS = 45_000

#: 문서가 뜨기 전에 넣는 글. 시간에 기대어 달라지던 것을 멈춘다.
#: - 무작위 번호는 늘 같은 차례로 나온다. 도면 코드가 뽑는 것과 다른 코드가 뽑는 것, 다시 그릴 때마다 빈자리를 재느라 뽑는 것을 따로
#:   센다. 느린 화면을 재는 표본은 뽑히지 않는다. 빈자리를 재는 것은 함수 이름으로 알아보니, 새 화면은 이름을 줄이지 않은 묶음
#:   (vite 의 build.minify 를 false 로)으로 견준다. 줄인 묶음으로 돌리면 도형 번호가 모두 다르게 나온다.
#: - 자동 저장은 장면이 시킬 때 하고, 비상 백업은 고치자마자 한다.
#: - 떠 있는 알림은 그 장면을 적은 뒤에 진다. 시트를 되살리는 띠는 그대로 둔다.
#: - 한꺼번에 올린 그림은 한 장씩 차례로 올라간다. 놓이는 차례가 먼저 온 답을 따르기 때문이다.
#: - 시트를 그림으로 옮기는 일과 대기함에 넣기, 전달, 도면방 보내기는 앞의 요청과 대기함 그림을 다 받은 뒤에 한다. 그림으로 옮길 때 문서를
#:   통째로 베끼며 대기함 그림을 다시 받는데, 그 사이에 옛 그림이 치워지면 없다고 나올 때도 있고 안 나올 때도 있다.
#: - 폴더를 고르는 창이 없는 브라우저로 만들어, 내보낸 파일을 내려받게 한다.
#: - 칸 배치에서 통째로 숨겨 둔 종류 딱지도 보일 때의 크기로 잰다. 숨기 전에 재었는지가 그때그때 달라, 뒤에 다시 보일 때의 자리까지
#:   달라지기 때문이다.
STEADY = r"""(() => {
  const seeds = {drawing: 20261216, measure: 20261216, other: 20261217};
  Math.random = () => { const road = new Error().stack, from = road.split('\n')[2] || ''; if (/rum-/.test(from)) return 0.99;
    const who = /partFreshPlan|partBasePlan/.test(road) ? 'measure' : /\/drawing\/|\/dist\/drawing-/.test(from) ? 'drawing' : 'other';
    const seed = seeds[who] = (seeds[who] + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const every = window.setInterval.bind(window);
  window.qaTicks = [];
  window.setInterval = (work, ms, ...rest) => { if (ms !== AUTOSAVE_MS) return every(work, ms, ...rest); window.qaTicks.push(work); return -window.qaTicks.length; };
  const soon = window.setTimeout.bind(window), drop = window.clearTimeout.bind(window), late = new Map();
  window.setTimeout = (work, ms, ...rest) => {
    if (ms === 2000) return soon(work, 50, ...rest);
    if (!(ms >= 4000 && ms <= 12000) || ms === 6000) return soon(work, ms, ...rest);
    const id = -1 - ++window.qaLateCount; late.set(id, [work, ms]); return id;
  };
  window.qaLateCount = 0;
  window.clearTimeout = id => (late.delete(id) ? undefined : drop(id));
  window.qaLate = () => { for (const [id, [work, ms]] of [...late]) if (ms < 10000) { late.delete(id); work(); } };
  const send = window.fetch.bind(window);
  let line = Promise.resolve(), busy = 0;
  const count = going => { busy += 1; going.catch(() => 0).then(() => soon(() => { busy -= 1; }, 100)); return going; };
  const calm = async () => { for (let nth = 0, still = 0; nth < 40 && still < 3; nth++) { await new Promise(next => soon(next, 150));
    still = !busy && [...document.querySelectorAll('.dws-pending-thumb')].every(one => { one.loading = 'eager'; return one.complete; }) ? still + 1 : 0; } };
  let shoot; Object.defineProperty(window, 'html2canvas', {configurable: true, get: () => shoot, set: real => {
    shoot = Object.assign((...given) => calm().then(() => real(...given)), real); }});
  window.fetch = (road, ...rest) => {
    const to = String(road && road.url || road);
    if (/\/(sheet-png|transfer-drawing|push-manual)$/.test(to)) return calm().then(() => count(send(road, ...rest)));
    if (!/drawing-wizard\/(asset|import-attachment)$/.test(to)) return count(send(road, ...rest));
    const mine = line.then(() => send(road, ...rest));
    line = mine.catch(() => 0).then(() => new Promise(next => soon(next, 150)));
    return mine;
  };
  for (const side of ['offsetWidth', 'offsetHeight']) {
    const {get} = Object.getOwnPropertyDescriptor(HTMLElement.prototype, side);
    Object.defineProperty(HTMLElement.prototype, side, {configurable: true, get() {
      const box = this.offsetParent ? null : this.closest('.dws-pbadges');
      if (!box) return get.call(this);
      box.style.setProperty('display', 'block', 'important');
      const size = get.call(this);
      box.style.removeProperty('display');
      return size; }});
  }
  delete window.showDirectoryPicker;
})();""".replace("AUTOSAVE_MS", str(AUTOSAVE_MS))

#: 적은 장면에 떠 있던 알림을 지운다.
LATE = "() => window.qaLate && window.qaLate()"
