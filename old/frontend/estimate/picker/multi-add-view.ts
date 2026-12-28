/** 여러 개 고르기 창의 모양. 찾기 칸, 체크 줄, 아래 단추 두 개다. */
import type { ItemGroup, Item, Picked } from './multi-add-model';
import { button, createGroup, createShell, element, setGroupOpen, type Shell } from './shell';

export interface View extends Shell {
  search: HTMLInputElement;
  body: HTMLElement;
  add: HTMLButtonElement;
}

export interface Actions {
  close(): void;
  manual(): void;
  confirm(): void;
}

/** 찾는 중에는 맞는 묶음만 펼쳐 보이고, 찾는 글을 지우면 모두 접는다. */
function applyFilter(body: HTMLElement, written: string): void {
  const query = written.trim().toLowerCase();
  body.querySelectorAll<HTMLElement>('.wd-madd-group').forEach((group) => {
    let shown = 0;
    group.querySelectorAll<HTMLElement>('.wd-madd-opt').forEach((row) => {
      const match = !query || row.getAttribute('data-search')!.includes(query);
      row.style.display = match ? '' : 'none';
      if (match) shown += 1;
    });
    group.style.display = shown ? '' : 'none';
    setGroupOpen(group, group.querySelector('.wd-madd-group__list')!, !!query && shown > 0);
  });
}

function searchBox(body: HTMLElement): { wrap: HTMLElement; search: HTMLInputElement } {
  const wrap = element('div', 'wd-madd-panel__search');
  const search = element('input', 'wd-madd-search-input');
  search.type = 'text';
  search.setAttribute('placeholder', '검색…');
  search.addEventListener('input', () => applyFilter(body, search.value));
  wrap.append(search);
  return { wrap, search };
}

export function createView(actions: Actions): View {
  const shell = createShell('wd-madd', actions.close);
  const body = element('div', 'wd-madd-panel__body');
  const { wrap, search } = searchBox(body);
  const foot = element('div', 'wd-madd-panel__foot');
  const add = button('wd-madd-btn wd-madd-btn--primary', '', actions.confirm);
  foot.append(button('wd-madd-btn wd-madd-btn--ghost', '직접입력 행', actions.manual), add);
  shell.panel.append(wrap, body, foot);
  document.body.append(shell.backdrop, shell.panel);
  return { ...shell, search, body, add };
}

function checkRow(item: Item, picked: Map<string, Picked>, changed: () => void): HTMLElement {
  const row = element('label', 'wd-madd-opt');
  row.setAttribute('data-search', `${item.label} ${item.meta}`.toLowerCase());
  const box = element('input', 'wd-madd-opt__cb');
  box.type = 'checkbox';
  // 같은 묶음에 같은 이름과 값이 두 번 있으면 하나로 센다.
  const key = item.picked.value;
  box.checked = picked.has(key);
  if (box.checked) row.classList.add('is-checked');
  box.addEventListener('change', () => {
    if (box.checked) picked.set(key, item.picked);
    else picked.delete(key);
    row.classList.toggle('is-checked', box.checked);
    changed();
  });
  row.append(box, element('span', 'wd-madd-opt__label', item.label), element('span', 'wd-madd-opt__meta', item.meta));
  return row;
}

/** 처음에는 모든 묶음을 접어 둔다. */
export function renderGroups(body: HTMLElement, groups: ItemGroup[], picked: Map<string, Picked>, changed: () => void): void {
  body.textContent = '';
  if (!groups.length) {
    body.append(element('div', 'wd-madd-empty', '등록된 항목이 없습니다. 제품 설정에서 추가하세요.'));
    return;
  }
  for (const { label, items } of groups) {
    const { group, header, list } = createGroup('wd-madd', label, items.length);
    list.append(...items.map((item) => checkRow(item, picked, changed)));
    header.addEventListener('click', () => setGroupOpen(group, list, !group.classList.contains('is-open')));
    body.append(group);
    setGroupOpen(group, list, false);
  }
}

export function showCount(view: View, count: number): void {
  view.add.textContent = count > 0 ? `추가 (${count})` : '추가';
  view.add.disabled = count === 0;
}
