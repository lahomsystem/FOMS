/** 펜 찍기가 됐는지 안 됐는지 센다. 주소에 `?pendebug=1` 이 있을 때만 세고, 도면 펜의 진단 띠가 읽는다. */

import { ask, offer } from '../../shell/hub';

interface Counts {
  tries: number;
  hits: number;
  /** 새로 누른 뒤 브라우저의 click 도 왔다. */
  native: number;
  /** 펜을 뗐다는 알림보다 필압이 먼저 약해졌다. */
  early: number;
  move: number;
  out: number;
  long: number;
  gap: number;
  /** 그림 칸이 가져갔다. */
  stage: number;
  /** 누른 뒤 화면이 바뀌기까지 걸린 시간. */
  ms: number[];
}

interface TapStat {
  line: () => string;
  counts: () => Counts | null;
}

const NAME = 'FomsPenTapStat';
const ZERO: Counts = { tries: 0, hits: 0, native: 0, early: 0, move: 0, out: 0, long: 0, gap: 0, stage: 0, ms: [] };

/** 세지 않으면 null 이다. 탭에서 처음 연 주소로 정하고, 화면을 옮겨도 이어서 센다. */
const tally: Counts | null = (() => {
  const before = ask<TapStat>(NAME);
  if (before) return before.counts();
  return /[?&]pendebug=1(&|$)/.test(window.location.search) ? { ...ZERO, ms: [] } : null;
})();

export const isCounting = (): boolean => tally !== null;

export function count(...names: Exclude<keyof Counts, 'ms'>[]): void {
  if (tally) for (const name of names) tally[name] += 1;
}

/** 누른 때부터 화면이 다음에 그려질 때까지를 잰다. 마지막 200번만 남긴다. */
export function timeNextPaint(pressedAt: number): void {
  if (!tally) return;
  const { ms } = tally;
  requestAnimationFrame(() => {
    ms.push(Math.round(performance.now() - pressedAt));
    if (ms.length > 200) ms.shift();
  });
}

function line(): string {
  if (!tally) return '';
  const { tries, hits, native, early, move, out, long, gap, stage, ms } = tally;
  const average = ms.length ? Math.round(ms.reduce((sum, one) => sum + one, 0) / ms.length) : 0;
  const longest = Math.max(0, ...ms);
  return `펜 찍기 ${tries} · 됨 ${hits}(브라우저 click 도 옴 ${native} · 필압 약해져 뗌 ${early}) · 안 됨 ${move + out + long + gap + stage}(움직임 ${move} · 밖에서 뗌 ${out}`
    + ` · 오래 댐 ${long} · 틈 ${gap} · 그림 칸이 먹음 ${stage}) · 반응 평균 ${average}ms 최대 ${longest}ms`;
}

export function offerTapStat(): void {
  offer<TapStat>(NAME, { line, counts: () => tally && { ...tally, ms: [...tally.ms] } }, { forOldScripts: true });
}
