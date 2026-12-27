/** 통화 메모를 말로 받아 적는다. */

interface Heard {
  resultIndex: number;
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
}

interface Recognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((ev: Heard) => void) | null;
  onerror: ((ev: { error?: string } | null) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
}

declare global {
  interface Window {
    SpeechRecognition?: new () => Recognition;
    webkitSpeechRecognition?: new () => Recognition;
  }
}

let recognition: Recognition | null = null;

export function setMicStatus(sheet: Element, msg: string): void {
  const el = sheet && sheet.querySelector('[data-foms-call-log-mic-status]');
  if (el) {
    el.textContent = msg || '';
  }
}

export function stopRecognition(): void {
  if (recognition) {
    try {
      recognition.stop();
    } catch (_err) {
      /* 멈춤을 두 번 불러도 탈이 없다 */
    }
    recognition = null;
  }
}

function heardText(ev: Heard): string {
  let transcript = '';
  for (let i = ev.resultIndex; i < ev.results.length; i += 1) {
    // 차례 번호가 길이 안이고, 결과마다 첫 후보가 늘 있다.
    transcript += ev.results[i]![0]!.transcript;
  }
  return transcript.trim();
}

function listen(rec: Recognition, sheet: Element, mic: Element): void {
  const memo = sheet.querySelector<HTMLTextAreaElement>('[name="call_memo"]');
  rec.onresult = function (ev) {
    const transcript = heardText(ev);
    if (memo && transcript) {
      memo.value = memo.value ? (memo.value + ' ' + transcript) : transcript;
    }
  };
  rec.onerror = function (ev) {
    // 오류는 삼키지 않고 상태 글로 보여 준다.
    setMicStatus(sheet, '음성 인식 오류: ' + (ev && ev.error ? ev.error : '알 수 없음'));
    recognition = null;
    mic.setAttribute('aria-pressed', 'false');
  };
  rec.onend = function () {
    recognition = null;
    mic.setAttribute('aria-pressed', 'false');
    setMicStatus(sheet, '');
  };
}

// 한국어로 받아 적는다. 듣는 중에 한 번 더 누르면 멈춘다.
export function toggleMic(sheet: Element, mic: Element): void {
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Rec) {
    return;
  }
  if (recognition) {
    stopRecognition();
    mic.setAttribute('aria-pressed', 'false');
    setMicStatus(sheet, '');
    return;
  }
  const rec = new Rec();
  recognition = rec;
  rec.lang = 'ko-KR';
  rec.interimResults = false;
  rec.continuous = false;
  mic.setAttribute('aria-pressed', 'true');
  setMicStatus(sheet, '듣는 중...');
  listen(rec, sheet, mic);
  try {
    rec.start();
  } catch (err) {
    setMicStatus(sheet, '음성 인식을 시작할 수 없습니다.');
    recognition = null;
    mic.setAttribute('aria-pressed', 'false');
  }
}
