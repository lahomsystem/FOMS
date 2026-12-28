/**
 * 사용자 수정 화면의 '보이는 메뉴' 칸.
 *
 * 저장되는 것은 줄마다의 체크뿐이고, 팀 기본값에서 무엇을 더하고 뺐는지는 서버가 계산한다. 여기서는 보이는 개수와 다른 줄의 표시를
 * 맞추고, 보이는 메뉴가 하나도 없으면 보내지 않는다.
 */

type MarkKind = 'plus' | 'minus';

const MARK_TEXT: Readonly<Record<MarkKind, string>> = { plus: '이 사람만 보임', minus: '이 사람만 숨김' };

interface Panel {
  root: HTMLElement;
  /** 고를 수 있는 줄의 체크 칸. */
  boxes: readonly HTMLInputElement[];
  teamDefault: ReadonlySet<string>;
  /** 때에 따라 보이는 줄. 이것만 남으면 빈 메뉴가 될 수 있어 '하나 이상'에 세지 않는다. 서버도 똑같이 센다. */
  conditional: ReadonlySet<string>;
}

export function startMenuChoice(root: HTMLElement): void {
  const panel: Panel = {
    root,
    boxes: [...root.querySelectorAll<HTMLInputElement>('[data-menu-item]')].filter((box) => !box.disabled),
    teamDefault: readNames(root.dataset.menuDefault),
    conditional: readNames(root.dataset.menuConditional),
  };
  root.addEventListener('change', (event) => {
    if (!(event.target instanceof Element) || !event.target.matches('[data-menu-item]')) return;
    showZeroNotice(panel, false);
    refresh(panel);
  });
  root.querySelector('[data-menu-reset]')?.addEventListener('click', () => resetToTeam(panel));
  root.querySelector('[data-menu-zero-close]')?.addEventListener('click', () => showZeroNotice(panel, false));
  root.closest('form')?.addEventListener('submit', (event) => refuseEmptyMenu(panel, event));
  refresh(panel);
}

function readNames(json: string | undefined): ReadonlySet<string> {
  return new Set(JSON.parse(json || '[]') as string[]);
}

function nameOf(box: HTMLInputElement): string {
  return box.dataset.menuItem ?? '';
}

/** 체크를 팀 기본값으로 되돌린다. 저장은 따로 눌러야 한다. */
function resetToTeam(panel: Panel): void {
  panel.boxes.forEach((box) => { box.checked = panel.teamDefault.has(nameOf(box)); });
  showZeroNotice(panel, false);
  refresh(panel);
}

function refresh(panel: Panel): void {
  const different = panel.boxes.filter((box) => box.checked !== panel.teamDefault.has(nameOf(box)));
  panel.boxes.forEach((box) => mark(box, different.includes(box)));
  const count = panel.root.querySelector('[data-menu-count]');
  if (count) count.textContent = `${panel.root.dataset.menuTotal}개 중 ${panel.boxes.filter((box) => box.checked).length}개 보임`;
  const teamNote = document.querySelector<HTMLElement>('[data-menu-team-note]');
  if (teamNote) teamNote.hidden = different.length === 0;
}

function mark(box: HTMLInputElement, isDifferent: boolean): void {
  const label = box.closest('.foms-menu-choice__row')?.querySelector<HTMLElement>('[data-menu-mark]');
  if (!label) return;
  const kind: MarkKind = box.checked ? 'plus' : 'minus';
  label.classList.toggle('foms-menu-choice__mark--plus', isDifferent && kind === 'plus');
  label.classList.toggle('foms-menu-choice__mark--minus', isDifferent && kind === 'minus');
  label.textContent = isDifferent ? MARK_TEXT[kind] : '';
  label.hidden = !isDifferent;
}

function refuseEmptyMenu(panel: Panel, event: Event): void {
  if (panel.boxes.some((box) => box.checked && !panel.conditional.has(nameOf(box)))) return;
  event.preventDefault();
  showZeroNotice(panel, true);
}

function showZeroNotice(panel: Panel, isShown: boolean): void {
  const notice = panel.root.querySelector<HTMLElement>('[data-menu-zero]');
  if (!notice) return;
  notice.hidden = !isShown;
  if (isShown) notice.scrollIntoView({ block: 'center' });
}
