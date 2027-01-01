/** 공장 묶음과 그 안의 줄, 항목 추가 칸을 그린다. 누르는 표시는 data-pf-* 만 쓴다. 목록 창의 스크립트가 같은 누름을 듣지 않게 하려는 것이다. */
import { isEnglish, raw, whenText } from '../lib/words';
import { ISSUE_LABELS } from '../list/rows';
import { attr, el } from './nodes';
import type { FactoryData, FactoryGroup, FactoryItem } from './requests';

function issueBox(it: FactoryItem): HTMLDivElement {
  const wrap = el('div', 'foms-packing-row__issue');
  const toggle = attr(attr(el('button', 'foms-packing-row__issue-btn', '누락 신고'), 'data-pf-issue-toggle'), 'aria-expanded', 'false');
  toggle.type = 'button';
  const chips = attr(attr(el('div', 'foms-packing-issue-chips'), 'role', 'group'), 'aria-label', '누락 사유 선택');
  chips.hidden = true;
  Object.entries(ISSUE_LABELS).forEach(([code, label]) => {
    const active = it.issue === code ? ' foms-packing-issue-chip--active' : '';
    const chip = attr(el('button', 'foms-packing-issue-chip' + active, label), 'data-pf-issue', code);
    chip.type = 'button';
    chips.appendChild(chip);
  });
  wrap.appendChild(toggle);
  wrap.appendChild(chips);
  return wrap;
}

function checkBox(it: FactoryItem, can: boolean | undefined): HTMLInputElement {
  const cb = attr(el('input', 'foms-packing-row__check'), 'data-pf-check');
  cb.type = 'checkbox';
  cb.checked = !!it.checked;
  cb.disabled = !can;
  return cb;
}

function rowBody(it: FactoryItem): HTMLSpanElement {
  const body = el('span', 'foms-packing-row__body');
  body.appendChild(raw(el('span', 'foms-packing-row__label', it.label)));
  if (it.issue && ISSUE_LABELS[it.issue]) {
    body.appendChild(el('span', 'foms-packing-row__issue-label', '누락 · ' + ISSUE_LABELS[it.issue]));
  }
  if (it.checked && it.by_name) {
    body.appendChild(raw(el('span', 'foms-packing-row__meta', it.by_name + (it.at ? ' · ' + whenText(it.at) : ''))));
  }
  return body;
}

function row(it: FactoryItem, can: boolean | undefined): HTMLLIElement {
  const li = attr(el('li', 'foms-packing-row foms-pf__row' + (it.checked ? ' foms-packing-row--checked' : '') +
    (it.issue ? ' foms-packing-row--issue' : '')), 'data-pf-key', it.key);
  const main = el('label', 'foms-packing-row__main foms-pf__main');
  main.appendChild(checkBox(it, can));
  main.appendChild(rowBody(it));
  main.appendChild(el('span', 'foms-packing-row__qty', '×' + (it.qty || 1)));
  li.appendChild(main);
  if (can) li.appendChild(issueBox(it));
  return li;
}

export function group(g: FactoryGroup, items: FactoryItem[]): HTMLElement {
  const sec = attr(el('section', 'foms-pf__g foms-pf__g--' + g.factory), 'aria-label', g.label);
  const head = el('h6', 'foms-pf__gh');
  head.appendChild(el('b', 'foms-fac foms-fac--' + g.factory, g.label));
  head.appendChild(el('span', 'foms-pf__n', g.checked + '/' + g.total));
  sec.appendChild(head);
  if (!g.can_check) sec.appendChild(el('p', 'foms-pf__note', g.label + ' 줄은 ' + g.label + '에서 체크해요.'));
  const list = attr(el('ul', 'foms-packing-list foms-pf__list'), 'aria-label', g.label + ' 패킹 체크리스트');
  items.forEach((it) => list.appendChild(row(it, g.can_check)));
  sec.appendChild(list);
  return sec;
}

function factoryPick(groups: FactoryGroup[]): HTMLSelectElement {
  const pick = attr(el('select', 'form-select foms-pf__addf'), 'aria-label', '공장');
  pick.name = 'factory';
  groups.filter((g) => g.can_check).forEach((g) => {
    const opt = el('option', null, g.label);
    opt.value = String(g.factory);
    pick.appendChild(opt);
  });
  return pick;
}

/** 체크할 수 있는 공장이 둘이면 어느 공장 항목인지 고르는 칸도 넣는다. */
export function addForm(d: FactoryData): HTMLFormElement {
  const form = attr(attr(el('form', 'foms-packing-add foms-pf__add'), 'data-pf-add'), 'autocomplete', 'off');
  // 이 표시가 없으면 셸이 찾기 폼으로 보고 화면을 옮겨 창이 닫힌다.
  form.setAttribute('data-foms-erp-no-shell', '1');
  const label = attr(attr(el('input', 'form-control foms-packing-add__label'), 'placeholder', '항목 추가 (예: 상판 유리)'), 'aria-label', '추가 항목 이름');
  label.name = 'label';
  form.appendChild(label);
  if ((d.can_check || []).length > 1) form.appendChild(factoryPick(d.groups || []));
  const qty = attr(attr(attr(el('input', 'form-control foms-packing-add__qty'), 'min', 1), 'step', 1), 'aria-label', '수량');
  qty.type = 'number';
  qty.name = 'qty';
  qty.value = '1';
  form.appendChild(qty);
  const btn = el('button', 'foms-btn foms-btn--secondary foms-btn--sm foms-packing-add__btn', '추가');
  btn.type = 'submit';
  form.appendChild(btn);
  return form;
}

/** 창 머리의 출발 보고 글. 영어 보기에서는 직원 이름만 따로 감싸 번역하지 않게 한다. */
export function departedLine(status: HTMLElement, d: FactoryData): void {
  const name = d.departed_at && d.departed_by_name ? ' · ' + d.departed_by_name : '';
  const english = isEnglish();
  status.textContent = d.departed_at ? '출발 보고됨 · ' + whenText(d.departed_at) + (english ? '' : name) : '';
  if (name && english) raw(status.appendChild(document.createElement('span'))).textContent = name;
  status.hidden = !d.departed_at;
}
