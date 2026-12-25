/** PC 목록의 찾기 줄 · 단계와 경보 단추 · 줄 펼치기 · 첨부 단추 · 종 숫자. */
import { firstTime } from '../lib/kept';
import { AttachmentWindow } from './attachments';
import { openDetail } from './detail';
import { newStore } from './detail-data';
import { shareName } from './shared-names';
import { countBadge } from './shared-parts';

const FOCUS_DELAY_MS = 500;
const FOCUS_SHOWN_MS = 2500;
const ALIGN_AGAIN_MS = 120;
/** 위쪽 메뉴가 없을 때 비워 둘 높이와, 메뉴 아래에 남길 틈. */
const NAV_HEIGHT = 56;
const NAV_GAP = 8;
const FILTERS = ['stage', 'alert_type', 'urgent', 'has_alert', 'team', 'q'];

type Field = HTMLInputElement | HTMLSelectElement;

/** 다른 화면이 주소에 적어 보낸 주문으로 옮겨 잠깐 칠해 둔다. */
function focusOrder(root: HTMLElement): void {
  const orderId = new URLSearchParams(window.location.search).get('focus_order');
  if (!orderId) return;
  setTimeout(() => {
    const row = Array.from(root.querySelectorAll<HTMLElement>('.erp-main-row[data-order-id]')).find((each) => each.dataset.orderId === orderId);
    if (!row) return;
    row.scrollIntoView({ behavior: 'smooth', block: 'center' });
    row.classList.add('table-info');
    setTimeout(() => row.classList.remove('table-info'), FOCUS_SHOWN_MS);
  }, FOCUS_DELAY_MS);
}

const fieldOf = (form: HTMLFormElement, name: string): Field | null => form.querySelector<Field>(`[name="${name}"]`);

function clear(field: Field | null): void {
  if (!field) return;
  if (field instanceof HTMLInputElement && field.type === 'checkbox') field.checked = false;
  else field.value = '';
}

/** 그 이름의 칸이 없으면 숨은 칸을 만들어 붙인다. */
function fieldOrHidden(form: HTMLFormElement, name: string): Field {
  const found = fieldOf(form, name);
  if (found) return found;
  const made = document.createElement('input');
  made.type = 'hidden';
  made.name = name;
  form.append(made);
  return made;
}

/** 글로 찾을 때는 단계와 팀을 가리지 않고 모두 뒤진다. 주소에 있던 경보 조건은 이어 간다. */
function prepareSearch(form: HTMLFormElement): void {
  if (fieldOf(form, 'q')?.value.trim()) {
    clear(fieldOf(form, 'stage'));
    clear(fieldOf(form, 'team'));
  }
  const alertType = new URLSearchParams(window.location.search).get('alert_type');
  if (alertType) fieldOrHidden(form, 'alert_type').value = alertType;
}

/** 조건을 하나만 건다. 이미 걸린 것을 또 누르면 푼다. */
function applyFilter(form: HTMLFormElement, name: string, value: string): void {
  for (const other of FILTERS) if (other !== name) clear(fieldOf(form, other));
  const field = fieldOrHidden(form, name);
  field.value = field.value === value ? '' : value;
  form.submit();
}

function bindFilterButtons(root: HTMLElement, form: HTMLFormElement | null): void {
  const bind = (selector: string, name: string, valueOf: (button: HTMLElement) => string | undefined): void => {
    for (const button of root.querySelectorAll<HTMLElement>(selector)) {
      const press = (): void => { if (form) applyFilter(form, name, valueOf(button) || ''); };
      button.addEventListener('click', press);
      button.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        press();
      });
    }
  };
  bind('.erp-pro-pipeline__stage[data-stage]', 'stage', (button) => button.dataset.stage);
  bind('.erp-pro-alert[data-alert-type]', 'alert_type', (button) => button.dataset.alertType);
}

function bindSearch(form: HTMLFormElement): void {
  form.addEventListener('submit', () => prepareSearch(form));
  for (const field of form.querySelectorAll('[data-cons-filter-submit]')) field.addEventListener('change', () => form.submit());
}

function alignUnderNav(panel: HTMLElement): void {
  const height = document.querySelector<HTMLElement>('nav.navbar')?.offsetHeight ?? NAV_HEIGHT;
  const title = panel.querySelector('.erp-order-detail-title') ?? panel;
  const top = window.scrollY + title.getBoundingClientRect().top - height - NAV_GAP;
  window.scrollTo({ top: Math.max(0, top), behavior: 'auto' });
}

/** 상세를 채우면 높이가 달라지므로 채운 뒤에 두 번 더 맞춘다. */
function bindPanels(root: HTMLElement, open: (orderId: number) => Promise<void>): void {
  for (const panel of root.querySelectorAll<HTMLElement>('.collapse[id^="order-detail-collapse-"]')) {
    const align = (): void => alignUnderNav(panel);
    panel.addEventListener('shown.bs.collapse', async () => {
      align();
      await open(parseInt(panel.id.replace('order-detail-collapse-', ''), 10));
      requestAnimationFrame(align);
      setTimeout(align, ALIGN_AGAIN_MS);
    });
  }
}

/** 구독은 화면을 떠나도 남으므로 화면 요소를 붙들지 않고 그릴 때마다 찾는다. `hidden` 은 공용 종 스크립트가 맡는다. */
function renderCount(count: number): void {
  const badge = document.getElementById('notification-badge');
  if (!badge) return;
  if (count > 0) badge.textContent = count > 99 ? '99+' : String(count);
  badge.classList.toggle('is-counted', count > 0);
}

export function bindPcList(root: HTMLElement): void {
  const store = newStore();
  const attachments = new AttachmentWindow(root, store);
  const form = root.querySelector<HTMLFormElement>('#erp-filters-form');
  focusOrder(root);
  if (form) bindSearch(form);
  bindFilterButtons(root, form);
  bindPanels(root, shareName(root, 'loadOrderDetail', (orderId) => openDetail(root, store, orderId)));
  const openFiles = shareName(root, 'openAttachmentsPreview', (orderId) => attachments.open(orderId));
  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>('.erp-btn-attachments-preview');
    if (button) void openFiles(Number(button.dataset.orderId));
  });
  const badge = countBadge();
  if (badge?.subscribe && firstTime('constructionHomeBadge')) {
    badge.subscribe('erp-construction-page-badge', renderCount);
    badge.startPolling();
  }
}
