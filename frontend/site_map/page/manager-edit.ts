/** 목록에서 담당자를 바꾼다. 이름을 적거나 저장된 담당자 목록에서 고른다. */
import { postData, reasonText, Refused, type Envelope } from '../../shell/api';
import { html, setHtml } from '../../shell/html';
import { loadOrderDetail } from '../phone-sheet/detail';
import { loadMap } from './load-map';
import { currentOrders, selectedOrderId, setCurrentOrders } from './state';

let managerNames: readonly string[] = [];
/** 열려 있는 담당자 목록을 닫는 함수. 닫혀 있으면 null 이다. */
let closeOpenDropdown: (() => void) | null = null;

/** 고를 수 있는 담당자 이름을 받아 둔다. */
export function setMapManagers(names: readonly string[]): void {
  managerNames = names;
}

function closeMapManagerDropdown(): void {
  closeOpenDropdown?.();
  closeOpenDropdown = null;
}

/** 누르는 순간 움직이게 한다. 바로 뒤에 오는 click 은 같은 손짓이라 넘긴다. */
function bindMapManagerActionButton(button: HTMLButtonElement, handler: () => void): void {
  let handledByPointer = false;
  const handle = (event: Event): void => {
    event.preventDefault();
    event.stopPropagation();
    handler();
  };
  button.addEventListener('pointerdown', (event) => {
    handledByPointer = true;
    handle(event);
  });
  button.addEventListener('click', (event) => {
    if (handledByPointer) {
      handledByPointer = false;
      return;
    }
    handle(event);
  });
}

/** 바뀐 담당자를 목록에 적고, 그 주문의 상세가 열려 있으면 다시 받는다. */
export function applyMapManagerValue(orderId: number, managerName: string): void {
  const name = managerName.trim();
  document.querySelectorAll(`.map-manager-name[data-order-id="${orderId}"]`).forEach((span) => {
    span.textContent = name || '-';
  });
  setCurrentOrders(currentOrders.map((order) => (order.id === orderId ? { ...order, manager_name: name } : order)));
  if (selectedOrderId !== orderId) return;
  const detailPanel = document.getElementById('order-detail-panel');
  if (detailPanel && detailPanel.style.display !== 'none') void loadOrderDetail(orderId);
}

interface ButtonLook {
  action: string;
  color: string;
  label: string;
  title: string;
  icon: string;
}

const CLEAR: ButtonLook = { action: 'clear', color: 'btn-outline-secondary', label: '담당자 삭제', title: '담당자 삭제', icon: 'fa-times' };
const LIST: ButtonLook = { action: 'list', color: 'btn-outline-secondary', label: '담당자 목록 열기', title: '저장된 담당자 목록', icon: 'fa-list' };
const SAVE: ButtonLook = { action: 'save', color: 'btn-primary', label: '담당자 저장', title: '저장', icon: 'fa-check' };

function makeButton(look: ButtonLook, handler: () => void): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = `btn btn-sm ${look.color} map-manager-edit__button`;
  button.setAttribute('aria-label', look.label);
  button.title = look.title;
  button.dataset.mapManagerAction = look.action;
  setHtml(button, html`<i class="fas ${look.icon}"></i>`);
  bindMapManagerActionButton(button, handler);
  return button;
}

function makeInput(name: string): HTMLInputElement {
  const input = document.createElement('input');
  input.type = 'text';
  input.value = name;
  input.className = 'form-control form-control-sm map-manager-edit__input';
  input.placeholder = '담당자 입력';
  return input;
}

/** 이름 칸과 단추들. 칸이 비면 지우기 단추를 못 누르게 한다. */
function makeEditor(orderId: number, name: string): { wrap: HTMLElement; input: HTMLInputElement } {
  const wrap = document.createElement('div');
  wrap.id = 'map-manager-edit-wrap';
  wrap.className = 'map-manager-edit';
  const input = makeInput(name);

  const submit = (): void => {
    const nextValue = input.value.trim();
    closeMapManagerEdit();
    void saveMapManager(orderId, nextValue);
  };
  const clearButton = makeButton(CLEAR, () => {
    input.value = '';
    submit();
  });
  const syncClearButton = (): void => {
    clearButton.disabled = !input.value.trim();
    clearButton.classList.toggle('is-disabled', clearButton.disabled);
  };
  syncClearButton();

  wrap.append(input, clearButton);
  if (managerNames.length) {
    const listButton = makeButton(LIST, () => showMapManagerDropdown(listButton, orderId, input));
    wrap.append(listButton);
  }
  wrap.append(makeButton(SAVE, submit));

  input.addEventListener('input', syncClearButton);
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      submit();
    } else if (event.key === 'Escape') {
      closeMapManagerEdit();
    }
  });
  return { wrap, input };
}

export function openMapManagerEdit(btnEl: HTMLElement, orderId: number): void {
  closeMapManagerEdit();
  const infoRow = btnEl.closest('.order-info-row');
  if (!infoRow) return;
  infoRow.classList.add('order-info-row--manager');
  const nameSpan = infoRow.querySelector<HTMLElement>('.map-manager-name');
  if (!nameSpan) return;

  const shownName = nameSpan.textContent!.trim();
  const { wrap, input } = makeEditor(orderId, shownName === '-' ? '' : shownName);
  nameSpan.style.display = 'none';
  btnEl.style.display = 'none';
  nameSpan.after(wrap);
  input.focus();
  input.select();
}

function closeMapManagerEdit(): void {
  const wrap = document.getElementById('map-manager-edit-wrap');
  const infoRow = wrap?.closest('.order-info-row');
  infoRow?.querySelectorAll<HTMLElement>('.map-manager-name, .btn-map-assign-manager').forEach((element) => {
    element.style.display = '';
  });
  infoRow?.classList.remove('order-info-row--manager');
  wrap?.remove();
  closeMapManagerDropdown();
}

/** 단추 아래에 목록을 둔다. 아래가 좁으면 위로 올린다. */
function placeDropdown(dropdown: HTMLElement, anchorEl: HTMLElement): void {
  const rect = anchorEl.getBoundingClientRect();
  dropdown.style.right = `${window.innerWidth - rect.right}px`;
  if (window.innerHeight - rect.bottom < 250) dropdown.style.bottom = `${window.innerHeight - rect.top + 2}px`;
  else dropdown.style.top = `${rect.bottom + 2}px`;
}

function makeDropdownItem(orderId: number, name: string): HTMLElement {
  const item = document.createElement('a');
  item.className = 'dropdown-item map-manager-dropdown__item';
  item.href = '#';
  item.textContent = name;
  item.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    closeMapManagerEdit();
    void saveMapManager(orderId, name);
  });
  return item;
}

function showMapManagerDropdown(anchorEl: HTMLElement, orderId: number, inputEl: HTMLInputElement): void {
  closeMapManagerDropdown();
  const dropdown = document.createElement('div');
  dropdown.id = 'map-manager-dropdown';
  dropdown.className = 'dropdown-menu show map-manager-dropdown';
  placeDropdown(dropdown, anchorEl);
  dropdown.append(...managerNames.map((name) => makeDropdownItem(orderId, name)));

  const closing = new AbortController();
  closeOpenDropdown = () => {
    closing.abort();
    dropdown.remove();
  };
  document.body.appendChild(dropdown);
  // 목록을 연 그 손짓이 곧바로 목록을 닫지 않게 한 박자 뒤에 단다.
  window.requestAnimationFrame(() => {
    document.addEventListener('pointerdown', (event) => {
      const pressed = event.target as Node;
      if (dropdown.contains(pressed) || anchorEl.contains(pressed)) return;
      closeMapManagerDropdown();
      if (!inputEl.contains(pressed)) inputEl.focus();
    }, { capture: true, signal: closing.signal });
  });
}

/** 서버가 거절한 까닭. 서버는 까닭을 `message` 에도, `error` 에도 적는다. */
export function serverErrorText(status: number, body: Envelope<unknown> | null): string {
  const text = reasonText(body?.message) || reasonText(body?.error);
  if (text) return text;
  if (status === 403) return '권한 또는 요청 검증 실패(403). 페이지를 새로고침한 뒤 다시 시도해 주세요.';
  if (status === 401) return '로그인이 필요합니다. 페이지를 새로고침해 주세요.';
  return `서버 오류(${status})`;
}

async function saveMapManager(orderId: number, managerName: string): Promise<void> {
  const value = managerName.trim();
  try {
    await postData(`/api/erp/measurement/update/${orderId}`, { field: 'manager', value },
      (response, body) => serverErrorText(response.status, body));
    applyMapManagerValue(orderId, value);
    void loadMap();
  } catch (error) {
    const kind = error instanceof Refused ? '실패' : '오류';
    alert(`담당자 저장 ${kind}: ${(error as Error).message}`);
  }
}
