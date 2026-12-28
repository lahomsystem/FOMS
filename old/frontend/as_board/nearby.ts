/** 가까운 일정 찾기 창을 열고, 찾은 일정에 잇는다. */
import { buildAsDashboardUrl } from './config';
import { failureText, succeeded } from './json-answer';
import { closestOf } from './listen';
import { orderIdOf } from './orders';
import { newModal, scheduleMap } from './outside';
import { postScheduleLink, unlinkSchedule } from './schedule-link';
import { refPoint, runSearch, searching } from './search';
import { markScheduleLinkApplied } from './search-results';
import { errorText, showFeedback } from './state';

const CONFIRM_UNLINK = '이 기준 일정 매칭을 해제할까요? 출고 일정에 넣어 바뀐 방문일과 담당은 매칭 전으로 되돌립니다(그 뒤 직접 바꾼 값은 그대로 둡니다).';

const addressInput = () => document.getElementById('scheduleSearchAddr') as HTMLInputElement | null;

export async function onFindScheduleClick(e: MouseEvent): Promise<void> {
  const button = closestOf(e, '.find-schedule-btn');
  if (!button) return;
  const modal = document.getElementById('scheduleSearchModal');
  if (!modal) {
    alert('페이지를 새로고침(F5) 해주세요.');
    location.reload();
    return;
  }
  const { address = '', lat, lng, linkedRefOrderId = '' } = button.dataset;
  const input = addressInput();
  if (input) input.value = address;
  searching.orderId = orderIdOf(button);
  searching.linkedRefId = linkedRefOrderId;
  newModal(modal).show();
  await runSearch(address, lat, lng);
}

/** 고친 주소로 다시 찾는다. 주문에 적힌 자리는 옛 주소의 것이라 보내지 않는다. */
export async function onSearchRetry(): Promise<void> {
  const address = addressInput()?.value.trim();
  if (address) await runSearch(address);
}

/** 찾은 줄 안에 글을 남기는 함수. 남길 칸이 없으면 알림 띠에 띄운다. */
function noticeIn(button: Element): (text: string) => void {
  const box = button.closest('.list-group-item')?.querySelector('.as-schedule-link-msg');
  if (!box) return (text) => showFeedback(text, true);
  box.textContent = '';
  return (text) => { box.textContent = text; };
}

/**
 * 고른 일정에 잇는다. 방문일과 담당은 서버가 함께 바꾼다. 방문일이 이미 다르면 물어보고,
 * 바꾸겠다고 하면 다시 보낸다. 바꾸지 않겠다고 하면 false 다.
 */
async function linkTo(orderId: string, { refOrderId = '', refDate = '' }: DOMStringMap): Promise<boolean> {
  const body = { action: 'link', ref_order_id: parseInt(refOrderId, 10) };
  let answer = await postScheduleLink(orderId, body);
  if (!answer.ok && answer.data.code === 'AS_VISIT_CONFLICT') {
    const current = answer.data.existing_visit_date || '';
    const next = answer.data.ref_date || refDate;
    if (!window.confirm(`AS 방문일이 ${current}로 지정돼 있습니다. 기준 일정(${next})으로 바꿀까요?`)) return false;
    answer = await postScheduleLink(orderId, { ...body, force: true });
  }
  if (!succeeded(answer)) throw new Error(failureText(answer, '매칭에 실패했습니다.'));
  return true;
}

/** 찾은 줄 전체가 주문으로 가는 링크라, 링크가 열리지 않게 먼저 막는다. */
export async function onScheduleLinkClick(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.js-as-schedule-link');
  if (!button) return;
  e.stopPropagation();
  e.preventDefault();
  const { orderId } = searching;
  if (!orderId) return;
  const notify = noticeIn(button);
  const unlinks = button.classList.contains('js-as-schedule-unlink');
  if (unlinks && !window.confirm(CONFIRM_UNLINK)) return;
  button.disabled = true;
  try {
    if (unlinks) {
      await unlinkSchedule(orderId, '매칭 해제에 실패했습니다.');
    } else if (!await linkTo(orderId, button.dataset)) {
      button.disabled = false;
      notify('방문일을 바꾸지 않아 매칭하지 않았습니다.');
      return;
    }
  } catch (error) {
    button.disabled = false;
    notify(errorText(error) || (unlinks ? '매칭 해제 중 오류가 발생했습니다.' : '매칭 중 오류가 발생했습니다.'));
    return;
  }
  searching.linkedRefId = unlinks ? '' : button.dataset.refOrderId || '';
  markScheduleLinkApplied(unlinks ? null : button);
  window.location.href = buildAsDashboardUrl({ focus_order: orderId });
}

export function onScheduleMapClick(e: MouseEvent): void {
  const button = closestOf(e, '.schedule-map-btn');
  if (!button) return;
  e.stopPropagation();
  e.preventDefault();
  const modalEl = document.getElementById('scheduleMapModal');
  const lat = parseFloat(button.dataset.lat ?? '');
  const lng = parseFloat(button.dataset.lng ?? '');
  if (!modalEl || !refPoint?.lat || !refPoint.lng || !Number.isFinite(lat) || !Number.isFinite(lng)) return;
  const { address = '', name = '', scoreText = '' } = button.dataset;
  scheduleMap()?.open({ modalEl, ref: refPoint, target: { lat, lng, address, name }, scoreText });
}
