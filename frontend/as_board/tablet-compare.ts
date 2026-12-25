/**
 * 태블릿 가로 AS 전후 대조 카드의 [일정 변경] · [AS 완료] 단추와 방문일 글.
 * 카드는 휴대폰 새 화면을 쓰는 사람에게만 그려진다. 카드가 없는 화면에서는 눌릴 것이 없다.
 * 방문일 저장은 날짜 칸이 스스로 한다(date-inputs.ts).
 */
import { ask, oldScriptRan } from '../shell/hub';
import { closestOf, listen } from './listen';

/** 옛 스크립트가 문서에 이벤트를 달았다는 표시. */
const OLD_MARK = '__FOMS_TABLET_AS_COMPARE_BOUND';

interface Toasts {
  Toast?: { getOrCreateInstance(element: Element, options: { delay: number }): { show(): void } };
}

/** 서버와 같은 한국 시각의 오늘(YYYY-MM-DD). */
function todayKstIso(): string {
  const now = new Date();
  const kst = new Date(now.getTime() + now.getTimezoneOffset() * 60000 + 9 * 3600000);
  let month = String(kst.getMonth() + 1);
  let day = String(kst.getDate());
  if (month.length < 2) month = '0' + month;
  if (day.length < 2) day = '0' + day;
  return kst.getFullYear() + '-' + month + '-' + day;
}

/**
 * 지금 화면의 알림 띠에 글을 띄운다. 저장하는 사이 화면이 바뀌면 새 화면의 띠에 뜬다.
 * 띠나 띄우는 도구가 없으면 실패만 콘솔에 남긴다.
 */
function showToast(message: string, isError = false): void {
  const box = document.getElementById('saveToast');
  const toasts = ask<Toasts>('bootstrap')?.Toast;
  if (!box || !toasts) {
    if (isError) console.warn('[tablet-as-compare]', message);
    return;
  }
  const text = document.getElementById('toastMessage');
  if (text) text.textContent = message;
  box.classList.toggle('bg-danger', isError);
  box.classList.toggle('bg-success', !isError);
  toasts.getOrCreateInstance(box, { delay: 2000 }).show();
}

function findCard(element: Element): HTMLElement | null {
  return element.closest<HTMLElement>('.foms-as-compare-card');
}

/** 카드의 방문일 칸에서 달력을 연다. */
function openReschedule(button: Element): void {
  const card = findCard(button);
  if (!card) return;
  const input = card.querySelector<HTMLInputElement>('.editable-date-as[data-field="as_visit_date"]');
  if (!input) {
    showToast('방문일 입력을 찾지 못했습니다.', true);
    return;
  }
  input.focus();
  if (typeof input.showPicker !== 'function') return;
  try {
    input.showPicker();
  } catch {
    // 달력을 못 여는 기기에서는 칸에 바로 적는다.
  }
}

/** 저장이 끝난 카드를 'AS완료'로 바꿔 그린다. */
function markCardComplete(button: Element): void {
  const card = findCard(button);
  if (card) {
    card.classList.remove('is-pending');
    const badge = card.querySelector('.foms-as-compare-card__status');
    if (badge) {
      badge.textContent = 'AS완료';
      badge.classList.remove('foms-stage-badge--cs');
      badge.classList.add('foms-stage-badge--completed');
    }
  }
  const done = document.createElement('span');
  done.className = 'foms-as-compare-btn foms-as-compare-btn--done';
  done.setAttribute('aria-disabled', 'true');
  done.title = 'AS 완료됨';
  done.innerHTML = '<i class="fas fa-check" aria-hidden="true"></i><span>완료됨</span>';
  if (button.parentNode) button.parentNode.replaceChild(done, button);
}

async function saveCompleted(orderId: string): Promise<void> {
  const res = await fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'same-origin',
    body: JSON.stringify({ order_id: orderId, field_name: 'as_completed_date', new_value: todayKstIso() }),
  });
  const data = (await res.json()) as { success?: boolean; message?: string } | null;
  if (!data || !data.success) throw new Error((data && data.message) || 'AS 완료 저장에 실패했습니다.');
}

/** 완료일을 오늘로 저장한다. 그러면 서버가 상태를 AS 완료로 바꾼다. */
async function completeAs(button: HTMLButtonElement): Promise<void> {
  const orderId = button.dataset.orderId;
  if (!orderId || button.disabled) return;
  button.disabled = true;
  try {
    await saveCompleted(orderId);
    markCardComplete(button);
    showToast('AS 완료로 처리했습니다.');
  } catch (error) {
    button.disabled = false;
    showToast('저장 실패: ' + String((error as Error | null)?.message || error || ''), true);
  }
}

function onClick(e: Event): void {
  const reschedule = closestOf(e, '.foms-as-compare-reschedule');
  if (reschedule) {
    e.preventDefault();
    openReschedule(reschedule);
    return;
  }
  const complete = closestOf<HTMLButtonElement>(e, '.foms-as-compare-complete');
  if (!complete) return;
  e.preventDefault();
  void completeAs(complete);
}

/** 날짜 칸 위에 겹쳐 보이는 글을 새 값으로 바꾼다. */
function syncVisitDateText(e: Event): void {
  const input = e.target instanceof HTMLInputElement ? e.target : null;
  if (!input || !input.classList.contains('foms-as-compare-visit__date')) return;
  const text = input.closest('.foms-as-compare-visit__datewrap')?.querySelector('.foms-as-compare-visit__datetext-value');
  if (text) text.textContent = input.value || '미정';
}

/** 옛 스크립트가 켜져 있으면 그쪽에 맡긴다. 뒤늦게 켜질 수 있어 이벤트가 올 때마다 본다. */
export function listenTabletCompare(): void {
  const unlessOld = (act: (e: Event) => void) => (e: Event): void => { if (!oldScriptRan(OLD_MARK)) act(e); };
  listen(document, 'click', unlessOld(onClick));
  listen(document, 'change', unlessOld(syncVisitDateText));
}
