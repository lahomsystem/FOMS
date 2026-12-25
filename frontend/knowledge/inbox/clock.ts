/** 승인 대기 — 카드 한 장을 본 시간을 잰다. */

export interface Clock {
  see(id: string | number, amount: number): void;
  point(id: string | number): void;
  wake(on: boolean): void;
  forget(id: string | number): void;
  ms(id: string | number): number;
}

/** 순수 시계 — now() 로 시각을 읽는다. see(id, 보이는 정도 — 0 이면 안 보임) · point(손이 간 id) · wake(창이 앞에 있나) · ms(id) · forget(id). */
/** 손이 간 카드가 보이면 그 카드, 아니면 가장 많이 보이는 카드(같으면 세던 카드). */
function pick(seen: Record<string, number>, pointed: string | null, current: string | null): string | null {
  if (pointed !== null && seen[pointed]! > 0) return pointed;
  let best: string | null = null;
  let top = 0;
  Object.keys(seen).forEach(function (id) {
    const amount = seen[id]!;
    if (amount > top || (amount === top && id === current)) { top = amount; best = id; }
  });
  return best;
}

export function make(now: () => number): Clock {
  const spent: Record<string, number> = {};
  const seen: Record<string, number> = {};
  let current: string | null = null;
  let pointed: string | null = null;
  let since = 0;
  let awake = true;

  function stop(): void {
    if (current === null) return;
    spent[current] = (spent[current] || 0) + Math.max(0, now() - since);
    current = null;
  }

  function settle(): void {
    const best = awake ? pick(seen, pointed, current) : null;
    if (best === current) return;
    stop();
    if (best !== null) { current = best; since = now(); }
  }

  return {
    see: function (id, amount) {
      const key = String(id);
      if (amount > 0) seen[key] = amount; else delete seen[key];
      settle();
    },
    point: function (id) { pointed = String(id); settle(); },
    wake: function (on) { awake = !!on; settle(); },
    forget: function (id) {
      const key = String(id);
      delete seen[key];
      if (pointed === key) pointed = null;
      settle();
    },
    ms: function (id) {
      const key = String(id);
      const total = (spent[key] || 0) + (key === current ? Math.max(0, now() - since) : 0);
      return Math.round(total);
    }
  };
}

/** 화면에 붙인 시계 — startClock() 이 만든다. */
interface Running {
  now: () => number;
  clock: Clock;
  nodes: Record<string, Element>;
  first: Record<string, number>;
  io: IntersectionObserver | null;
  ro: ResizeObserver | null;
}

let running: Running | null = null;

/** 보이는 정도를 시계에 알린다 — 절반 넘게 보이거나 화면 절반을 채우면 '보임'. */
function onSeen(run: Running, entry: IntersectionObserverEntry): void {
  const id = entry.target.getAttribute('data-ds-clock') || '';
  if (run.nodes[id] !== entry.target) return;  // 다시 그려 버린 옛 카드
  const half = (window.innerHeight || 0) / 2;
  const height = entry.intersectionRect ? entry.intersectionRect.height : 0;
  const enough = entry.isIntersecting && (entry.intersectionRatio > 0.5 || (half > 0 && height >= half));
  run.clock.see(id, enough ? (height || entry.intersectionRatio) : 0);
}

function observeSeen(run: Running): IntersectionObserver | null {
  if (!window.IntersectionObserver) return null;
  return new window.IntersectionObserver(function (entries) {
    entries.forEach(function (entry) { onSeen(run, entry); });
  }, { threshold: [0, 0.25, 0.5, 0.75, 1] });
}

/** 카드 키가 바뀌면 다시 잰다 — 비율 단계를 안 넘으면 IntersectionObserver 는 알려 주지 않는다(다시 지켜보면 새로 잰다). */
function observeSize(run: Running): ResizeObserver | null {
  const io = run.io;
  if (!io || !window.ResizeObserver) return null;
  return new window.ResizeObserver(function (entries) {
    entries.forEach(function (entry) {
      if (run.nodes[entry.target.getAttribute('data-ds-clock') || ''] !== entry.target) return;
      io.unobserve(entry.target);
      io.observe(entry.target);
    });
  });
}

/** 창이 앞에 있는지 · 손이 어느 카드에 갔는지 듣는다. */
function listen(run: Running): void {
  const hand = function (event: Event): void {
    const target = event.target as Element | null;
    const card = target && target.closest ? target.closest('[data-ds-clock]') : null;
    const id = card ? card.getAttribute('data-ds-clock') || '' : '';
    if (card && run.nodes[id] === card) run.clock.point(id);
  };
  document.addEventListener('visibilitychange', function () { run.clock.wake(document.visibilityState !== 'hidden'); });
  document.addEventListener('pointerover', hand, { passive: true });
  document.addEventListener('focusin', hand);
}

/** 화면의 시계를 켠다(한 번만). 켜기 전의 watch · done 은 아무 일도 하지 않고 ms 는 0 이다. */
export function startClock(): void {
  if (running) return;
  const now = function (): number {
    return window.performance && window.performance.now ? window.performance.now() : Date.now();
  };
  const run: Running = { now, clock: make(now), nodes: {}, first: {}, io: null, ro: null };
  run.io = observeSeen(run);
  run.ro = observeSize(run);
  listen(run);
  running = run;
}

/** 카드 하나를 지켜본다. */
export function watch(node: Element, id: string | number): void {
  if (!running) return;
  const { io, ro, nodes, first, now } = running;
  const key = String(id);
  if (io && nodes[key] && nodes[key] !== node) { io.unobserve(nodes[key]); if (ro) ro.unobserve(nodes[key]); }
  nodes[key] = node;
  node.setAttribute('data-ds-clock', key);
  if (io) io.observe(node);
  if (ro) ro.observe(node);
  else if (!Object.prototype.hasOwnProperty.call(first, key)) first[key] = now();
}

/** 잰 밀리초(못 쟀으면 0 — 보내는 쪽이 싣지 않는다). */
export function ms(id: string | number): number {
  if (!running) return 0;
  const key = String(id);
  if (running.io) return running.clock.ms(key);
  const { first, now } = running;
  return Object.prototype.hasOwnProperty.call(first, key) ? Math.max(0, Math.round(now() - first[key]!)) : 0;
}

/** 정한 카드 — 더는 세지 않는다. */
export function done(id: string | number): void {
  if (!running) return;
  const { io, ro, nodes, clock } = running;
  const key = String(id);
  if (io && nodes[key]) io.unobserve(nodes[key]);
  if (ro && nodes[key]) ro.unobserve(nodes[key]);
  delete nodes[key];
  clock.forget(key);
}
