/** 휴무 취소. 신청 창의 달력과 내 휴무 목록이 함께 쓴다. */
import type { DayoffBook, DayoffRequest } from './data';
import { canCancel, sendCancel } from './data';
import { monthDay } from '../days';
import { showToast } from './layers';

/** 여러 날을 한 번에 신청했으면 모두 함께 취소되므로, 묻는 글에 날짜를 다 적는다. */
function questionOf(days: string[], approved: boolean): string {
  const names = days.map(monthDay).join(', ') || '이 날';
  const single = approved ? `${names} 휴무를 취소할까요?` : `${names} 휴무 신청을 취소할까요?`;
  const question = days.length > 1 ? `같이 신청한 ${names}이 모두 취소됩니다. 취소할까요?` : single;
  return approved ? `${question}\n출고 일정에서도 휴무가 빠집니다.` : question;
}

/** 물어보고 취소한 뒤 휴무 정보를 새로 받는다. 취소됐으면 true 다. */
export async function cancelDayoff(book: DayoffBook, request: DayoffRequest, button: HTMLButtonElement): Promise<boolean> {
  const { info } = book;
  if (button.disabled || !info) return false;
  const approved = request.status === 'APPROVED';
  const days = (request.dates ?? []).filter((date) => canCancel(request, date, info));
  if (!window.confirm(questionOf(days, approved))) return false;
  button.disabled = true;
  const problem = await sendCancel(String(request.id));
  button.disabled = false;
  if (problem) {
    showToast(problem, 4000);
    return false;
  }
  showToast(approved ? '휴무를 취소했습니다.' : '휴무 신청을 취소했습니다.');
  await book.load();
  return true;
}
