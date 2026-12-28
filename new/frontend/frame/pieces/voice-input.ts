/**
 * 말로 적기. 검색 칸에는 알아들은 말을 뒤에 덧붙이고,
 * 주문 마법사의 입력칸에서는 확인을 받은 뒤 적혀 있던 글을 지우고 넣는다.
 */

import { ask, offer } from '../../shell/hub';
import { once } from './once';

type Mode = 'append' | 'confirm-replace';
type Field = HTMLInputElement | HTMLTextAreaElement;

interface Recognition extends EventTarget {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  start(): void;
}

type RecognitionClass = new () => Recognition;
type Heard = Event & { results: ArrayLike<ArrayLike<{ transcript: string }>> };
type WithSpeech = Window & { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass };

const speech = (window as WithSpeech).SpeechRecognition || (window as WithSpeech).webkitSpeechRecognition;

const toast = (message: string): void => { ask<(text: string) => void>('fomsShowToast')?.(message); };

function resolveWrap(input: Field, mode: Mode): HTMLElement | null {
  if (mode !== 'confirm-replace') return input.closest<HTMLElement>('.foms-search-overlay__input-wrap') || input.parentElement;
  // 입력칸만 감싸 오른쪽 안에 마이크를 둔다. 칸 배치에서 마이크가 다음 줄로 밀리지 않게 한다.
  const existing = input.closest<HTMLElement>('.foms-voice-wrap');
  if (existing) return existing;
  const wrap = document.createElement('span');
  wrap.className = 'foms-voice-wrap';
  input.parentNode!.insertBefore(wrap, input);
  wrap.appendChild(input);
  input.classList.add('foms-voice-has-btn');
  return wrap;
}

function micButton(wrap: HTMLElement): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'foms-voice-btn';
  button.setAttribute('aria-label', '음성 입력');
  button.innerHTML = '<i class="fas fa-microphone" aria-hidden="true"></i>';
  wrap.appendChild(button);
  return button;
}

function write(input: Field, mode: Mode, event: Heard): void {
  const first = event.results[0]?.[0];
  const text = ((first ? first.transcript : '') || '').trim();
  if (!text) return;
  if (mode === 'confirm-replace') {
    if (!window.confirm(`"${text}"\n\n이 내용을 입력할까요?\n(기존 입력 내용은 지워집니다)`)) return;
    input.value = text;
  } else {
    input.value = (input.value ? `${input.value} ` : '') + text;
  }
  input.dispatchEvent(new Event('input', { bubbles: true }));
}

function listenTo(Speech: RecognitionClass, input: Field, mode: Mode, button: HTMLButtonElement): void {
  const rec = new Speech();
  rec.lang = 'ko-KR';
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  button.addEventListener('click', () => {
    try {
      rec.start();
      button.classList.add('is-active');
      ask<() => void>('fomsHapticTap')?.();
    } catch {
      toast('음성 입력을 시작할 수 없습니다');
    }
  });
  rec.addEventListener('result', (event) => { write(input, mode, event as Heard); });
  rec.addEventListener('end', () => { button.classList.remove('is-active'); });
  rec.addEventListener('error', () => {
    button.classList.remove('is-active');
    toast('음성 인식 실패');
  });
}

/** 같은 칸에는 두 번 붙이지 않는다. */
function attachMic(Speech: RecognitionClass, input: Field | null, mode: Mode): void {
  if (!input || input.dataset.fomsVoiceBound) return;
  input.dataset.fomsVoiceBound = '1';
  const wrap = resolveWrap(input, mode);
  if (!wrap) return;
  wrap.style.position = 'relative';
  listenTo(Speech, input, mode, micButton(wrap));
}

/** 마법사에서 마이크를 붙일 칸. 금액처럼 숫자만 받는 칸은 `data-foms-no-voice` 로 빼고, 숨긴 칸과 날짜 · 전화 칸에는 붙이지 않는다. */
function isWizardVoiceTarget(field: Field): boolean {
  if (field.hasAttribute('data-foms-no-voice')) return false;
  if (field.tagName === 'TEXTAREA') return true;
  if (field.tagName !== 'INPUT' || field.hidden) return false;
  const type = (field.getAttribute('type') || 'text').toLowerCase();
  return type === 'text' || type === 'search';
}

function install(Speech: RecognitionClass): void {
  const attachWizard = (scope: ParentNode | null): void => {
    scope?.querySelectorAll<Field>('textarea, input').forEach((field) => {
      if (isWizardVoiceTarget(field)) attachMic(Speech, field, 'confirm-replace');
    });
  };
  const init = (): void => {
    attachMic(Speech, document.getElementById('foms-search-input') as HTMLInputElement | null, 'append');
    attachWizard(document.getElementById('foms-wizard-root'));
  };

  offer('FomsVoiceInput', { attachWizard }, { forOldScripts: true });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
  // 화면을 갈아 끼우면 새 검색 칸이 들어오므로 그때 다시 붙인다.
  once('__FOMS_VOICE_INPUT_SWAP_BOUND', () => { document.addEventListener('foms:main-content-swapped', init); });
}

if (speech) install(speech);
