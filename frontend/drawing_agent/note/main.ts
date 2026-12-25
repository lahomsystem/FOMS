/** AI 도면팀원 노트의 질문에 답하기. 화면을 열 때마다 처음부터 다시 돈다. */
import { startScreen } from '../../shell/start';

const ANSWER_BUTTON = '.dan-btn[data-choice]';

interface Question {
  answer?: { choice: string; text: string; name?: string } | null;
}

/** 답을 남기는 주소가 돌려주는 것. */
interface AnswerReply {
  success?: boolean;
  message?: string;
  data?: { question?: Question } | null;
}

function buttons(card: Element): HTMLButtonElement[] { return Array.from(card.querySelectorAll<HTMLButtonElement>(ANSWER_BUTTON)); }

function busy(card: Element, on: boolean): void { buttons(card).forEach((b) => { b.disabled = on; }); }

/** 고른 답을 단추와 글로 보여 준다. */
function paint(card: Element, question?: Question | null): void {
  const ans = question?.answer;
  buttons(card).forEach((b) => b.setAttribute('aria-pressed', String(!!ans && b.getAttribute('data-choice') === ans.choice)));
  const out = card.querySelector('.dan-q-answer');
  if (out) out.textContent = ans ? `답: ${ans.text}${ans.name ? ` — ${ans.name}` : ''}` : '';
  card.classList.remove('dan-q-failed');
}

function fail(card: Element, message: string): void {
  const out = card.querySelector('.dan-q-answer');
  if (out) out.textContent = message;
  card.classList.add('dan-q-failed');
}

/** 답을 남긴다. 실패하면 그 질문 칸에 까닭을 적고, 어느 쪽이든 단추를 다시 켠다. */
async function answer(card: Element, choice: string | null): Promise<void> {
  busy(card, true);
  try {
    const r = await fetch(`/api/drawing-agent/notes/${encodeURIComponent(String(card.getAttribute('data-note')))}/answer`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ qid: card.getAttribute('data-q'), choice }),
    });
    const data = await r.json() as AnswerReply | null;
    if (!r.ok || !data || !data.success) throw new Error(data?.message || '답을 남기지 못했어요.');
    paint(card, data.data?.question);
  } catch (e) {
    fail(card, (e as Error).message || '답을 남기지 못했어요. 잠시 뒤 다시 눌러 주세요.');
  } finally {
    busy(card, false);
  }
}

function start(root: HTMLElement): void {
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest(ANSWER_BUTTON);
    const card = button?.closest('.dan-q');
    if (button && card) void answer(card, button.getAttribute('data-choice'));
  });
}

// 옛 스크립트는 window 에 남기는 이름이 없고, 화면이 바뀌면 뿌리와 함께 사라진다. 그래서 가려낼 이름을 비워 둔다.
startScreen('.dan-page[data-can-answer="1"]', '', start);
