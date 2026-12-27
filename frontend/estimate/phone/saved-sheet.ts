/** 휴대폰 화면의 머리줄과 저장된 견적 창. */
import { html, setHtml } from '../../shell/html';
import { isEditorLost, moveEditorHome } from './editor';

function setOpen(open: boolean): void {
  for (const part of document.querySelectorAll<HTMLElement>('.wd-msheet, .wd-msheet-backdrop')) part.hidden = !open;
  document.body.classList.toggle('wd-msheet-open', open);
}

const close = (): void => setOpen(false);

function goBack(): void {
  if (window.history.length > 1) window.history.back();
  else window.location.href = '/erp/dashboard';
}

export function buildHeader(): void {
  const settings = document.querySelector('a[href*="product-settings"]')?.getAttribute('href') ?? '/wdcalculator/product-settings';
  const header = document.createElement('header');
  header.className = 'wd-mhead';
  setHtml(header, html`
    <button type="button" class="wd-mhead__btn" data-wd-back aria-label="뒤로">‹</button>
    <div class="wd-mhead__title">견적 계산기</div>
    <div class="wd-mhead__actions">
      <button type="button" class="wd-mhead__btn" data-wd-saved aria-label="저장된 견적">🗂<span class="wd-mhead__dot" data-wd-saved-count></span></button>
      <a class="wd-mhead__btn" data-wd-settings aria-label="제품 설정" href="${settings}">⚙</a>
    </div>`);
  document.body.prepend(header);
  header.querySelector('[data-wd-back]')!.addEventListener('click', goBack);
  header.querySelector('[data-wd-saved]')!.addEventListener('click', () => setOpen(true));
}

/** 견적을 불러왔으면 창을 닫는다. 확인 창에서 그만뒀으면 고객명이 그대로라 열어 둔다. */
function closeAfterLoad(event: Event): void {
  const button = (event.target as Element).closest('.load-estimate-btn');
  if (!button) return;
  // 편집 상자가 닫히는 사이에는 상자가 화면 밖에 있다. 부른 견적의 쿠폰 · 배송비를 채울 칸이 그 안에 있어 먼저 제자리에 둔다.
  if (isEditorLost()) moveEditorHome();
  const wanted = button.closest('.saved-estimate-row')?.querySelector('.saved-estimate-customer-name')?.textContent?.trim();
  setTimeout(() => {
    const current = document.querySelector<HTMLInputElement>('#customerName')?.value.trim() ?? '';
    if (!wanted || current === wanted) close();
  }, 80);
}

/** 저장된 견적 목록을 통째로 옮겨 넣는다. 새로 그리지 않아 단추와 찾기 칸이 그대로 움직인다. */
export function buildSavedSheet(): void {
  const sidebar = document.querySelector('.saved-estimates-sidebar');
  if (!sidebar) return;
  const backdrop = document.createElement('div');
  backdrop.className = 'wd-msheet-backdrop';
  backdrop.hidden = true;
  const sheet = document.createElement('div');
  sheet.className = 'wd-msheet';
  sheet.hidden = true;
  setHtml(sheet, html`
    <div class="wd-msheet__grip"></div>
    <div class="wd-msheet__head"><span class="wd-msheet__title">저장된 견적</span><button type="button" class="wd-mhead__btn" data-wd-close aria-label="닫기">✕</button></div>
    <div class="wd-msheet__body"></div>`);
  document.body.append(backdrop, sheet);
  sheet.querySelector('.wd-msheet__body')!.append(sidebar);
  backdrop.addEventListener('click', close);
  sheet.querySelector('[data-wd-close]')!.addEventListener('click', close);
  // 불러오기 단추가 누른 일을 위로 올려 보내지 않으므로 내려가는 길에서 듣는다.
  sheet.addEventListener('click', closeAfterLoad, true);
}
