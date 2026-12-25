/** 협력사 홈. 시공 달력, 도면 확인 카드의 단추, 내 연락처 칸을 묶는다. */
import { bindApprove, bindJsonForm } from '../order/forms';
import { bindCalendar } from './calendar';

bindCalendar();
document.querySelectorAll<HTMLButtonElement>('[data-pp-approve-url]').forEach(bindApprove);
document.querySelectorAll<HTMLFormElement>('form[data-pp-json-url]').forEach(bindJsonForm);
