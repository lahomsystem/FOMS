/** 펜이 얼마나 늦는지 잰 값과, 진단 띠에 보일 한 줄. 서버로 보내지 않는다. */

export interface StrokeStat {
  start: number;
  at: number;
  /** 받은 펜 사건 수. */
  n: number;
  sum: number;
  max: number;
  pts: number;
  wait: number;
  /** 늦게 그려진 프레임 수. */
  long: number;
  /** 펜이 닿는 순간을 처리하는 데 걸린 시간. */
  down: number;
}

interface Stat {
  current: StrokeStat | null;
  last: StrokeStat | null;
  /** 예측 점이 -1 이면 없는 기기, 0 이면 아직 안 옴, 1 이면 온다. */
  predicted: number;
}

const pointer = window.PointerEvent?.prototype;
const RAW = 'onpointerrawupdate' in window;

export const stat: Stat = { current: null, last: null, predicted: pointer && 'getPredictedEvents' in pointer ? 0 : -1 };

export const now = (): number => performance.now();

export function openStat(start: number): void {
  stat.current = { start, at: start, n: 0, sum: 0, max: 0, pts: 0, wait: 0, long: 0, down: 0 };
}

export function closeStat(): void {
  if (stat.current) stat.last = stat.current;
  stat.current = null;
}

const tenth = (value: number): string => (Math.round(value * 10) / 10).toFixed(1);

function strokeText(stroke: StrokeStat | null): string {
  if (!stroke?.n) return ' · 아직 안 씀';
  const { n, pts, sum, max, wait, long, down } = stroke;
  const seconds = Math.max(100, stroke.at - stroke.start) / 1000;
  return ` · 사건 ${Math.round(n / seconds)}/초 · 점 ${tenth(pts / n)}/사건 · 처리 평균 ${tenth(sum / n)} · 최대 ${tenth(max)}ms`
    + ` · 대기 평균 ${tenth(wait / n)}ms · 긴 프레임 ${long} · 닿는 순간 ${tenth(down)}ms`;
}

function predictedText(): string {
  if (stat.predicted > 0) return '됨';
  return stat.predicted === 0 ? '안 옴' : '없음';
}

/** 지금 쓰는 획, 없으면 마지막 획의 기록. */
export function statLine(): string {
  return `펜 지연${strokeText(stat.current ?? stat.last)} · 저지연 캔버스 안 씀(검은 화면이라 끔) · 예측 점 ${predictedText()} · rawupdate ${RAW ? '있음' : '없음'}`;
}
