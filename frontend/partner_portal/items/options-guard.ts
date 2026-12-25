/** 옵션을 빠뜨린 품목이 있으면 저장과 도면 승인을 막는다. 도면을 승인할 때는 그 자리에서 고른 옵션을 함께 보낸다. */
import { setStatus } from '../upload/send';
import { isMissing, readOptions } from './options-state';

const ITEM_CARDS = '[data-pp-items] .pp-item';
const CONFIRM_CARDS = '[data-pp-confirm-options] .pp-item';

function markMissing(cards: Element[], missing: Element[]): void {
  for (const card of cards) {
    card.querySelector('[data-pp-optfield] .pp-optbox')?.classList.toggle('is-error', missing.includes(card));
  }
}

/** PC 에서는 왼쪽 목록에서 그 항목을 눌러 펼친다. */
function openFromRail(index: number): void {
  const railItem = document.querySelectorAll<HTMLElement>('[data-pp-rail-list] .rail-item')[index];
  if (railItem && window.matchMedia('(min-width: 768px)').matches) railItem.click();
}

function guideText(card: Element, index: number): string {
  const no = card.getAttribute('data-pp-item-no') || String(index + 1);
  if (card.querySelector('.pp-optline--custom')) return `항목 ${no} 커스텀 칸에 내용을 적어 주세요.`;
  return `항목 ${no} 옵션을 골라 주세요. 없으면 "옵션 없음"을 고르세요.`;
}

/** 옵션을 빠뜨린 품목이 있으면 참. 빠진 칸마다 빨간 테두리를 두르고, 첫 품목으로 옮겨 무엇을 할지 알린다. */
function blockIfMissing(selector: string): boolean {
  const cards = Array.from(document.querySelectorAll(selector));
  const missing = cards.filter(isMissing);
  markMissing(cards, missing);
  const [first] = missing;
  if (!first) return false;
  const index = cards.indexOf(first);
  if (selector === ITEM_CARDS) openFromRail(index);
  first.querySelector('[data-pp-optfield]')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  setStatus(guideText(first, index), true);
  return true;
}

/** 이 뒤에 묶인 저장 · 승인 코드가 돌지 않게 한다. */
function stop(event: Event): void {
  event.preventDefault();
  event.stopImmediatePropagation();
}

function clicked(event: Event, selector: string): HTMLButtonElement | null {
  return event.target instanceof Element ? event.target.closest<HTMLButtonElement>(selector) : null;
}

function guardSubmit(event: Event): void {
  if (event.target instanceof Element && event.target.id === 'ppNewOrder' && blockIfMissing(ITEM_CARDS)) stop(event);
}

function guardItemsSave(event: Event): void {
  if (clicked(event, '[data-pp-items-url]') && blockIfMissing(ITEM_CARDS)) stop(event);
}

type Answer = { success?: boolean; data?: { push_note?: string } | null; error?: unknown } | null;

/** 승인하고, 발주방에 보낸 결과로 알릴 글이 있으면 돌려준다. */
async function sendApproval(url: string, options: object): Promise<string | undefined> {
  const key = `pp-approve-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const response = await fetch(url, {
    method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ idempotency_key: key, options }),
  });
  const answer = await response.json().catch(() => null) as Answer;
  if (!answer?.success) throw new Error(String(answer?.error || '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.'));
  return answer.data?.push_note;
}

async function approve(button: HTMLButtonElement, url: string, cards: Element[]): Promise<void> {
  const options = Object.fromEntries(cards.map((card) => [card.getAttribute('data-pp-uid'), readOptions(card)]));
  button.disabled = true;
  try {
    const note = await sendApproval(url, options);
    if (note) window.alert(note);
    window.location.reload();
  } catch (error) {
    button.disabled = false;
    setStatus(error instanceof TypeError ? '보내지 못했습니다. 인터넷 연결을 확인해 주세요.' : (error as Error).message, true);
  }
}

/** 도면 탭에서 고를 옵션이 있을 때만 승인을 대신 맡는다. 없으면 승인 단추에 묶인 코드가 그대로 돈다. */
function guardApprove(event: Event): void {
  const button = clicked(event, '[data-pp-approve-url]');
  const url = button?.getAttribute('data-pp-approve-url') ?? '';
  const cards = Array.from(document.querySelectorAll(CONFIRM_CARDS));
  if (!button || !cards.length || !url.includes('/approve-drawing')) return;
  stop(event);
  if (blockIfMissing(CONFIRM_CARDS)) return;
  const question = button.getAttribute('data-pp-approve-confirm') || '이 도면과 옵션대로 제작을 시작할까요? 누르면 되돌릴 수 없습니다.';
  if (window.confirm(question)) void approve(button, url, cards);
}

/** 문서에서 내려가는 길(캡처 단계)에 들으므로, 단추와 폼에 묶인 저장 · 승인 코드보다 언제나 먼저 돈다. */
export function guardOptions(): void {
  document.addEventListener('submit', guardSubmit, true);
  document.addEventListener('click', guardItemsSave, true);
  document.addEventListener('click', guardApprove, true);
}
