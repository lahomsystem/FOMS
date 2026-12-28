/** 어느 화면에나 있는 알림 상자 · 위쪽 메뉴 · 전화번호 칸 · 상태 고르기 칸을 화면이 열릴 때 손본다. */

declare const bootstrap: { Alert: new (element: Element) => { close(): void } };

const ALERT_SHOWN_MS = 5000;
const STATUS_CLASSES = [
  'status-received', 'status-measured', 'status-regional_measured', 'status-scheduled', 'status-shipped_pending',
  'status-completed', 'status-as_received', 'status-as_completed', 'status-on_hold',
];

/** 직원이 답해야 하는 알림에는 `data-foms-no-autodismiss` 가 붙어 있어 닫지 않는다. */
function closeAlerts(): void {
  for (const alert of document.querySelectorAll('.alert:not([data-foms-no-autodismiss])')) new bootstrap.Alert(alert).close();
}

/** 지금 화면의 메뉴를 표시한다. 주문 수정 화면에서는 주문 목록 메뉴를 표시한다. */
function markCurrentMenu(): void {
  const { pathname, search } = window.location;
  for (const link of document.querySelectorAll('.navbar .nav-link')) {
    const path = link.getAttribute('href');
    if (path !== pathname && path !== pathname + search && !(pathname.includes('/edit/') && path === '/')) continue;
    link.classList.add('active');
    link.setAttribute('aria-current', 'page');
  }
}

/** 숫자만 남겨 3 · 4 · 4 자리로 끊는다. 열한 자리가 넘는 숫자는 버린다. */
function withHyphens(text: string): string {
  const digits = text.replace(/\D/g, '');
  return [digits.slice(0, 3), digits.slice(3, 7), digits.slice(7, 11)].filter(Boolean).join('-');
}

function startPhones(): void {
  const phones = document.querySelectorAll<HTMLInputElement>('input[name="phone"]');
  const byHand = document.querySelector<HTMLInputElement>('#manual_phone_input');
  const format = (phone: HTMLInputElement): void => {
    if (!byHand?.checked) phone.value = withHyphens(phone.value);
  };
  for (const phone of phones) {
    // 번호 뒤에 메모를 적어 둔 칸은 [수동입력]을 켜 둔다. 켜지 않으면 번호 모양을 맞추면서 메모가 지워진다.
    if (byHand && /[^0-9\s()+.-]/.test(phone.value)) byHand.checked = true;
    format(phone);
    phone.addEventListener('input', () => format(phone));
  }
  byHand?.addEventListener('change', () => phones.forEach(format));
}

function colorStatus(select: HTMLSelectElement): void {
  select.classList.remove(...STATUS_CLASSES);
  select.classList.add('status-dropdown');
  if (select.value) select.classList.add(`status-${select.value.toLowerCase()}`);
}

function startStatusSelects(): void {
  for (const select of document.querySelectorAll<HTMLSelectElement>('select[data-field="status"]')) {
    colorStatus(select);
    select.addEventListener('change', () => colorStatus(select));
  }
}

document.addEventListener('DOMContentLoaded', () => {
  window.setTimeout(closeAlerts, ALERT_SHOWN_MS);
  markCurrentMenu();
  startPhones();
  startStatusSelects();
});

// 시험이 이 파일을 불러 쓰려면 모듈이어야 한다.
export {};
