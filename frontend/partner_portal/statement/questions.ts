/** 금액 문의를 보내고, 받은 문의와 답을 다시 그린다. */
import { el, need } from '../dom';
import { post } from './post';

interface Question { line: string; asked_at: string; text: string; answer?: string | null }
type AskFields = HTMLFormControlsCollection & { text: HTMLTextAreaElement; line_ref: HTMLSelectElement };

function drawQuestions(root: HTMLElement, list: Question[]): void {
  const box = need(root, '[data-pp-statement-questions]');
  box.textContent = '';
  list.forEach((q) => {
    const li = box.appendChild(el('li'));
    li.appendChild(el('div', 'pp-sv__muted', `${q.line} · ${q.asked_at}`));
    li.appendChild(el('div', null, q.text));
    li.appendChild(q.answer ? el('div', 'pp-sv__answer', `답: ${q.answer}`) : el('div', 'pp-sv__muted', '답을 기다리는 중'));
  });
}

export function listenAsk(root: HTMLElement, status: (text: string) => void): void {
  const form = root.querySelector<HTMLFormElement>('[data-pp-statement-ask]');
  if (!form) return; // 취소된 명세서에는 묻는 칸이 없다
  const fields = form.elements as AskFields;
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const text = fields.text.value.trim();
    if (!text) { status('물어볼 내용을 적어 주세요.'); return; }
    const button = need<HTMLButtonElement>(form, 'button[type=submit]');
    button.disabled = true;
    const res = await post<{ questions?: Question[] }>(root.dataset.askUrl!, { line_ref: fields.line_ref.value, text });
    button.disabled = false;
    if (!res.ok) { status(res.message); return; }
    fields.text.value = '';
    drawQuestions(root, res.data?.questions || []);
    status('문의를 보냈습니다. 저희가 답을 달면 여기에 보입니다.');
  });
}
