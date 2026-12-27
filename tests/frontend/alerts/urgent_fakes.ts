/** 브라우저의 소리 장치와 탭 사이 통로를 흉내 낸다. 시킨 일을 모두 적는다. */
import type { Player } from './urgent_old_and_new';

export class FakeChannel {
  onmessage: ((event: { data: unknown }) => void) | null = null;

  constructor(name: string, private readonly player: Player) {
    player.log.push(['통로 엶', name]);
    player.channels.push(this);
  }

  postMessage(data: unknown): void {
    this.player.log.push(['다른 탭에 알림', data]);
  }
}

type Note = (word: string, ...rest: unknown[]) => void;

function param(name: string, note: Note): Record<string, (...values: unknown[]) => void> {
  const write = (word: string) => (...values: unknown[]) => { note(`${name}.${word}`, ...values.map((value) => (value instanceof Float32Array ? value.join(' ') : value))); };
  return { setValueAtTime: write('setValueAtTime'), linearRampToValueAtTime: write('linearRampToValueAtTime'), setValueCurveAtTime: write('setValueCurveAtTime') };
}

export class FakeAudio {
  state: string;
  currentTime = 3;
  destination = '스피커';
  onstatechange: (() => void) | null = null;
  readonly voices: { onended: (() => void) | null }[] = [];

  constructor(private readonly player: Player) {
    this.state = player.audioState;
    player.audios.push(this);
    player.log.push(['소리 장치 만듦']);
  }

  become(state: string): void {
    this.state = state;
    this.onstatechange?.();
  }

  resume(): Promise<void> {
    this.player.log.push(['깨움']);
    return this.player.resume(this);
  }

  async close(): Promise<void> {
    this.player.log.push(['소리 장치 닫음']);
    this.state = 'closed';
  }

  createPeriodicWave(real: Float32Array, imag: Float32Array): string {
    this.player.log.push(['음색', [...real], [...imag]]);
    return '사이렌 음색';
  }

  createGain(): unknown {
    return this.part('크기', { gain: param('gain', this.note) });
  }

  createOscillator(): unknown {
    const player = this.player;
    const voice = this.part('발진기', {
      onended: null,
      frequency: param('frequency', this.note),
      setPeriodicWave: (wave: unknown) => this.note('음색 씀', wave),
      start: (at: number) => this.note('시작', at),
      stop: (at?: number) => this.note('멈춤', at),
      set type(value: string) { player.log.push(['파형', value]); },
    });
    this.voices.push(voice as { onended: (() => void) | null });
    return voice;
  }

  /** 마지막 소리가 끝까지 울린 것처럼 한다. */
  finish(): void {
    this.voices[this.voices.length - 1]!.onended?.();
  }

  private readonly note: Note = (word, ...rest) => { this.player.log.push([word, ...rest]); };

  private part<T extends object>(name: string, own: T): T {
    return Object.assign(own, {
      connect: (to: unknown) => this.note(`${name} 이음`, typeof to === 'string' ? to : '다음 것'),
      disconnect: () => this.note(`${name} 끊음`),
    });
  }
}
