/** 설정의 "지사 실측비 · 운영비용" 상자: 지사 카드와, 지사를 더하는 칸. */

import { add, make } from '../../dom';
import type { Tab } from '../../state';
import type { Settings } from '../../types';
import { actions, button, settingBox } from '../kit';
import { branchCard } from './card';

const LEAD = '여기에 더한 지사만 실측비와 운영비용을 계산합니다. 다른 기사님 시공비는 그대로입니다. 실측비는 주문의 담당자가 이 지사인 집에 붙습니다.';

const cardsIn = (box: ParentNode): HTMLElement[] => [...box.querySelectorAll<HTMLElement>('[data-ip-branch]')];

/** 지사로 더할 수 있는 이름만 고르는 칸에 남긴다. */
function fillPick(box: ParentNode, pick: HTMLSelectElement, names: readonly string[]): void {
  const used = new Set(cardsIn(box).map((card) => card.getAttribute('data-ip-branch')));
  pick.textContent = '';
  for (const name of ['', ...names.filter((one) => !used.has(one))]) {
    const option = make('option', '', name || '지사로 더할 이름 고르기');
    option.value = name;
    add(pick, option);
  }
}

/** 그 지사 카드로 가서 거점 주소 칸에 초점을 둔다. */
function focusCard(box: ParentNode, name: string): void {
  const card = cardsIn(box).find((one) => one.getAttribute('data-ip-branch') === name);
  if (!card) return;
  card.scrollIntoView({ block: 'start' });
  card.querySelector<HTMLElement>('[data-ipb-addr]')?.focus({ preventScroll: true });
}

function pickSelect(): HTMLSelectElement {
  const pick = make('select', 's-ip-set-acct');
  pick.setAttribute('data-ipb-pick', '1');
  pick.setAttribute('aria-label', '지사로 더할 이름');
  return pick;
}

/** `focus` 에 지사 이름을 주면 상자가 화면에 붙은 뒤 그 카드로 간다. */
export function branchBox(tab: Tab, { workers = [] }: Settings, outNames: readonly string[], focus = ''): HTMLElement {
  const box = settingBox('지사 실측비 · 운영비용', LEAD, 's-ip-set-box--wide');
  box.setAttribute('data-ipb-box', '1');
  const saved = workers.map((worker) => worker.name);
  const names = [...saved, ...outNames.filter((name) => !saved.includes(name))];
  const list = make('div', 's-ipb-cards');
  const pick = pickSelect();
  const refill = (): void => { fillPick(box, pick, names); };
  for (const worker of workers) if (worker.branch) add(list, branchCard(tab, worker.name, worker.branch, refill));
  const more = button('+ 지사 더하기', 'data-ipb-add', { edits: true });
  more.addEventListener('click', () => {
    if (!pick.value) {
      pick.focus();
      return;
    }
    const card = branchCard(tab, pick.value, {}, refill);
    add(list, card);
    refill();
    card.querySelector<HTMLElement>('[data-ipb-addr]')?.focus();
  });
  add(box, list, actions(pick, more, button('저장', 'data-ip-save', { tone: 'pri' })));
  refill();
  if (focus) window.setTimeout(() => { focusCard(box, focus); }, 0);
  return box;
}
