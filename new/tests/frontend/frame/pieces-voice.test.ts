import { afterEach, describe, expect, it } from 'vitest';
import oldText from '../../../static/js/foms/voice-input.js?raw';
import { both, clean, click, put, win } from './pieces_pair';

const load = () => import('../../../frontend/frame/pieces/voice-input');

const PAGE = '<div class="foms-search-overlay__input-wrap"><input id="foms-search-input" value="부엌"></div>'
  + '<div id="foms-wizard-root"><textarea>상담</textarea><input type="text" value="1"><input type="search"><input>'
  + '<input type="date"><input type="tel"><input type="text" hidden><input type="text" data-foms-no-voice></div>';

let log: unknown[] = [];
let heard: (Recognition | null)[] = [];
let answer = true;
let broken = false;

class Recognition extends EventTarget {
  lang = '';
  interimResults = true;
  maxAlternatives = 5;
  constructor() { super(); heard.push(this); }
  start() {
    if (broken) throw new Error('busy');
    log.push(['start', this.lang, this.interimResults, this.maxAlternatives]);
  }
}

function prepare(name = 'SpeechRecognition'): void {
  log = [];
  heard = [];
  broken = false;
  document.body.innerHTML = PAGE;
  put(window, 'SpeechRecognition', undefined);
  put(window, 'webkitSpeechRecognition', undefined);
  put(window, name, Recognition);
  put(window, 'confirm', (text: string) => { log.push(['confirm', text]); return answer; });
  win.fomsShowToast = (text: string) => log.push(['toast', text]);
  win.fomsHapticTap = () => log.push('tap');
}

function say(at: number, transcript: string): void {
  const rec = heard[at]!;
  rec.dispatchEvent(Object.assign(new Event('result'), { results: [[{ transcript }]] }));
  rec.dispatchEvent(new Event('end'));
}

function use(): unknown[] {
  const look = () => [document.body.innerHTML, Array.from(document.querySelectorAll<HTMLInputElement>('input, textarea'), (one) => one.value)];
  const seen: unknown[] = [look(), heard.length];
  document.addEventListener('input', (event) => log.push(['input', (event.target as HTMLInputElement).value]));
  click('.foms-voice-btn');
  seen.push(look());
  say(0, ' 싱크대 ');
  say(0, '  ');
  answer = false;
  say(1, '거절');
  answer = true;
  say(1, '받음');
  heard[0]!.dispatchEvent(new Event('error'));
  broken = true;
  click('.foms-voice-btn');
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  seen.push(look(), heard.length);
  document.getElementById('foms-wizard-root')!.insertAdjacentHTML('beforeend', '<div class="card"><input type="text"></div>');
  win.FomsVoiceInput.attachWizard(document.querySelector('.card'));
  win.FomsVoiceInput.attachWizard(null);
  seen.push(look(), heard.length, log);
  return seen;
}

afterEach(clean);

describe('말로 적기', () => {
  it.each(['SpeechRecognition', 'webkitSpeechRecognition'])('%s 로 옛것과 똑같이 붙이고 적는다', async (name) => {
    const [before, after] = await both(oldText, load, () => prepare(name), use);
    expect(after).toEqual(before);
    expect(after[1]).toBe(5);
  });

  it('인식기가 없으면 아무것도 붙이지 않는다', async () => {
    const [before, after] = await both(oldText, load, () => { prepare(); put(window, 'SpeechRecognition', undefined); }, () => [document.body.innerHTML, win.FomsVoiceInput]);
    expect(after).toEqual(before);
    expect(after[1]).toBeUndefined();
  });
});
