/** 급한 알림과 생산 알람이 어떤 소리로, 언제 다시 울리는지 정한다. */

/** [음높이(Hz), 길이(초)]. 음높이 0 은 쉼이다. */
type Note = readonly [number, number];

/** 음을 차례로 적은 소리. `cycle` 은 뒤에 쉬는 때까지 넣은 한 마디의 길이(초)다. */
interface Tune { wave: OscillatorType; cycle: number; notes: readonly Note[] }

/** 급한 알림과 같은 사이렌으로 울리는 소리. 아무리 짧아도 `min` 초는 울린다. */
interface Siren { siren: true; min: number }

/** 음높이와 크기를 적고, 소리가 얼마나 긴지(초) 돌려준다. */
export type Write = (osc: OscillatorNode, volume: AudioParam, now: number) => number;

export const SOUNDS: Record<string, Tune | Siren> = {
  new: { wave: 'square', cycle: 2.6, notes: [[880, 0.22], [1320, 0.3], [0, 0.15], [880, 0.22], [1320, 0.3]] },
  stop: { siren: true, min: 6 },
  band: { wave: 'triangle', cycle: 0.5, notes: [[660, 0.5]] },
};

export const SIREN_GAIN = 0.12;
/** 공장은 시끄러워서 낼 수 있는 만큼 크게 낸다. 실제 크기는 기기 음량으로 맞춘다. */
export const FLOOR_GAIN = 0.9;

/** 생산 알람을 되풀이하는 때. [알람이 온 뒤 몇 초에, 몇 초 동안]. */
const REPEAT: readonly (readonly [number, number])[] = [[0, 20], [60, 6], [120, 6], [180, 6], [240, 6]];
/** 이만큼(초) 지나면 소리는 그치고 창만 남는다. */
export const LIMIT = 300;
/** 소리가 늦게 켜졌을 때 바로 울리는 길이(초). */
export const LATE_RING = 6;

/** 알림 종류에 맞는 생산 알람 소리의 이름. 생산 알람이 아니면 빈 글이고, 그때는 사이렌이 울린다. */
export function kindOf(name: unknown): string {
  const type = String(name || '');
  if (SOUNDS[type]) return type;
  // 멈춤을 다른 사람이 맡았다는 알림은 멈춤이 아니라 새 일 소리로 알린다.
  if (type.startsWith('PRODUCTION_FLOOR_NEW') || type === 'PRODUCTION_FLOOR_STOP_TAKEN') return 'new';
  if (type.startsWith('PRODUCTION_FLOOR_STOP')) return 'stop';
  if (type.startsWith('PRODUCTION_FLOOR_NOTICE')) return 'band';
  return '';
}

/** 알람이 온 지 `elapsed` 초일 때 남은 울림. [지금부터 몇 초 뒤, 몇 초 동안]. */
export function plan(elapsed: number): [number, number][] {
  const left: [number, number][] = [];
  for (const [at, seconds] of REPEAT) {
    const from = Math.max(at, elapsed);
    const end = at + seconds;
    if (from < end) left.push([from - elapsed, end - from]);
  }
  return left;
}

/** 사이렌의 음높이. 느린 오르내림에서 빠른 떨림으로 넘어가고, 바뀌는 자리는 늘 낮은음이라 음이 튀지 않는다. */
function frequencyCurve(seconds: number, isTest: boolean): Float32Array<ArrayBuffer> {
  const values = new Float32Array(Math.ceil(seconds * 256) + 1);
  const wailEnd = isTest ? 1.6 : 3.2;
  for (let i = 0; i < values.length; i += 1) {
    const t = seconds * i / (values.length - 1);
    const phase = t < wailEnd ? t / 1.6 : (t < 6.4 ? (t - wailEnd) / 0.4 : (t - 6.4) / 0.16);
    values[i] = 650 + 900 * (1 - Math.cos(2 * Math.PI * phase)) / 2;
  }
  return values;
}

/** 전자 사이렌처럼 날카롭게 들리는 음색. */
export function sirenWave(audio: AudioContext): PeriodicWave {
  return audio.createPeriodicWave(new Float32Array(9), new Float32Array([0, 1, 0.12, 0.45, 0.08, 0.2, 0.04, 0.1, 0.02]));
}

export function sirenOf(wave: PeriodicWave, seconds: number, isTest: boolean, peak: number): Write {
  return (osc, volume, now) => {
    osc.setPeriodicWave(wave);
    osc.frequency.setValueCurveAtTime(frequencyCurve(seconds, isTest), now, seconds);
    volume.setValueAtTime(0, now);
    volume.linearRampToValueAtTime(peak, now + 0.08);
    volume.setValueAtTime(peak, now + seconds - 0.15);
    volume.linearRampToValueAtTime(0, now + seconds);
    return seconds;
  };
}

function writeNote(osc: OscillatorNode, volume: AudioParam, [hertz, length]: Note, t: number): void {
  if (!hertz) return;
  osc.frequency.setValueAtTime(hertz, t);
  volume.setValueAtTime(0, t);
  volume.linearRampToValueAtTime(FLOOR_GAIN, t + 0.01);
  volume.setValueAtTime(FLOOR_GAIN, t + length - 0.01);
  volume.linearRampToValueAtTime(0, t + length);
}

/** `seconds` 안에 다 들어가는 마디만큼 되풀이한다. 적어도 한 마디는 낸다. */
export function tuneOf(tune: Tune, seconds: number): Write {
  const span = tune.notes.reduce((sum, [, length]) => sum + length, 0);
  return (osc, volume, now) => {
    osc.type = tune.wave;
    volume.setValueAtTime(0, now);
    let end = 0;
    for (let at = 0; at === 0 || at + span <= seconds + 1e-6; at += tune.cycle) {
      let t = now + at;
      for (const note of tune.notes) {
        writeNote(osc, volume, note, t);
        t += note[1];
      }
      end = at + span;
    }
    return end;
  };
}
