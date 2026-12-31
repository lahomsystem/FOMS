/** 설정 화면을 열고 닫고, 불러오고, 저장한다. 창이 아니라 탭 안의 화면이라 열면 달 화면이 가려진다. */

import { need } from '../dom';
import { reload } from '../load';
import type { Parts } from '../parts';
import { RequestFailed, request } from '../server';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { CrewAccount, SavedSettings, Settings } from '../types';
import { extraBoxes } from './extra-boxes';
import type { ExtraBoxes } from './extra-boxes';
import { collectForm, drawForm, listenToForm } from './form';
import { versionToEdit } from './version';

const LEAVE_QUESTION = '저장하지 않은 내용이 있습니다. 저장하지 않고 돌아갈까요?';

interface Screen {
  readonly tab: Tab;
  readonly view: HTMLElement;
  readonly form: HTMLElement;
  readonly message: HTMLElement;
  readonly dirtyMark: HTMLElement;
  readonly openButton: HTMLElement;
  readonly boxes: ExtraBoxes;
  /** 마지막으로 받은 설정. 받기 전이거나 닫혀 있으면 null 이다. */
  loaded: SavedSettings | null;
  /** 저장한 뒤의 답에는 계정이 없어, 불러올 때 받은 것을 계속 쓴다. */
  accounts: CrewAccount[];
  /** 다음에 그릴 때 거점 주소 칸으로 갈 지사 이름. 없으면 빈 글이다. */
  focusBranch: string;
  saving: boolean;
  /** 저장하지 않은 내용이 있다. */
  dirty: boolean;
}

const isOpen = ({ view }: Screen): boolean => !view.hidden;

function say({ message }: Screen, text: string, bad = false): void {
  message.textContent = text;
  message.hidden = !text;
  message.classList.toggle('is-bad', bad);
}

/** 실패한 까닭은 화면 위와 알림에 함께 보인다. */
function sayFailure(screen: Screen, text: string): void {
  say(screen, text, true);
  if (text) toast(screen.tab.root, text);
}

function setDirty(screen: Screen, dirty: boolean): void {
  screen.dirty = dirty;
  screen.dirtyMark.hidden = !dirty;
}

function lockSaving(screen: Screen, saving: boolean): void {
  screen.saving = saving;
  for (const button of screen.form.querySelectorAll<HTMLButtonElement>('[data-ip-save]')) button.disabled = saving;
}

function clear(screen: Screen): void {
  screen.form.textContent = '';
  screen.loaded = null;
  setDirty(screen, false);
}

function draw(screen: Screen, settings: Settings): void {
  const { form, tab, accounts, boxes, focusBranch } = screen;
  screen.focusBranch = '';
  drawForm(form, { settings, version: versionToEdit(settings), names: tab.state.names, accounts, focusBranch }, boxes);
}

async function read({ tab }: Screen): Promise<SavedSettings> {
  return (await request<SavedSettings>('GET', tab.urls.settings)).data as SavedSettings;
}

/** 화면에 그렸으면 true 를 준다. 답이 오기 전에 화면을 닫았으면 버린다. */
async function load(screen: Screen): Promise<boolean> {
  clear(screen);
  try {
    const answer = await read(screen);
    if (!isOpen(screen)) return false;
    screen.loaded = answer;
    screen.accounts = answer.accounts ?? [];
    draw(screen, answer.settings ?? {});
    return true;
  } catch (error) {
    say(screen, (error as Error).message, true);
    return false;
  }
}

function collect({ form, boxes }: Screen, { version, settings }: SavedSettings): object {
  return { base_version: version, settings: collectForm(form, settings ?? {}, boxes) };
}

/** 저장한 설정으로 다시 그리되, 보고 있던 자리는 그대로 둔다. 단가가 바뀌면 금액이 달라지므로 달 화면도 다시 받는다. */
async function send(screen: Screen, payload: object): Promise<void> {
  const { tab } = screen;
  const { data } = await request<SavedSettings>('PUT', tab.urls.settings, payload);
  const top = window.scrollY;
  screen.loaded = data as SavedSettings;
  draw(screen, screen.loaded.settings ?? {});
  window.scrollTo(0, top);
  setDirty(screen, false);
  say(screen, '저장했습니다. 금액을 새로 셉니다.');
  toast(tab.root, '설정을 저장했습니다.');
  await reload(tab);
}

/** 그사이 다른 사람이 저장했으면 최신 설정을 다시 받아 보인다. */
async function saveFailed(screen: Screen, error: Error): Promise<void> {
  if (!(error instanceof RequestFailed) || error.status !== 409) {
    sayFailure(screen, error.message);
    return;
  }
  await load(screen);
  sayFailure(screen, `${error.message} 최신 설정을 다시 불러왔으니, 고친 것을 다시 넣어 주세요.`);
}

async function save(screen: Screen): Promise<void> {
  if (screen.saving || !screen.loaded) return;
  let payload: object;
  try {
    payload = collect(screen, screen.loaded);
  } catch (error) {
    sayFailure(screen, (error as Error).message);
    return;
  }
  lockSaving(screen, true);
  say(screen, '저장하는 중입니다…');
  await send(screen, payload).catch((error: Error) => saveFailed(screen, error));
  lockSaving(screen, false);
}

function showView({ view, tab, openButton }: Screen, shown: boolean): void {
  view.hidden = !shown;
  tab.root.classList.toggle('is-ip-settings', shown);
  openButton.setAttribute('aria-pressed', String(shown));
}

async function open(screen: Screen): Promise<void> {
  const { tab } = screen;
  const title = tab.root.querySelector<HTMLElement>('#foms-settle-ip-settings-title');
  if (isOpen(screen)) {
    title?.focus();
    return;
  }
  if (!tab.boxes.issues.hidden) tab.parts.issues.hide();
  if (tab.state.panelKey) tab.parts.detail.close();
  showView(screen, true);
  title?.focus();
  say(screen, '불러오는 중입니다…');
  if (await load(screen)) say(screen, '');
}

function close(screen: Screen): void {
  if (!isOpen(screen)) return;
  if (screen.dirty && !window.confirm(LEAVE_QUESTION)) return;
  showView(screen, false);
  screen.openButton.focus();
  clear(screen);
  say(screen, '');
}

function listenToView(screen: Screen): void {
  const { form, openButton, tab } = screen;
  openButton.addEventListener('click', () => { void open(screen); });
  need(tab.root, 'settings-back').addEventListener('click', () => { close(screen); });
  form.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (target.closest('[data-ip-save]')) void save(screen);
    else if (target.closest('[data-ip-edit]')) setDirty(screen, true);
  });
  // 바로 계산해 보는 칸은 저장하는 값이 아니다.
  const touched = (event: Event): void => {
    if (screen.loaded && !(event.target as Element).closest('[data-ip-calc]')) setDirty(screen, true);
  };
  form.addEventListener('input', touched);
  form.addEventListener('change', touched);
}

/** 저장하지 않은 채 창을 닫거나 새로 고치면 브라우저가 묻게 한다. */
function askBeforeLeaving(screen: Screen): void {
  const ask = (event: BeforeUnloadEvent): void => {
    if (!isOpen(screen) || !screen.dirty) return;
    event.preventDefault();
    event.returnValue = '';
  };
  window.addEventListener('beforeunload', ask);
  screen.tab.stops.push(() => { window.removeEventListener('beforeunload', ask); });
}

export function settingsPart(tab: Tab): Parts['settings'] {
  const form = need(tab.root, 'settings-body');
  const screen: Screen = {
    tab,
    form,
    view: need(tab.root, 'settings-view'),
    message: need(tab.root, 'settings-msg'),
    dirtyMark: need(tab.root, 'settings-dirty'),
    openButton: need(tab.root, 'settings-open'),
    boxes: extraBoxes(tab, form),
    loaded: null,
    accounts: [],
    focusBranch: '',
    saving: false,
    dirty: false,
  };
  // 지운 줄은 어느 칸에 있었는지 알 수 없으므로, 줄을 지우는 쪽보다 먼저 듣는다.
  listenToView(screen);
  listenToForm(form);
  screen.boxes.listen();
  askBeforeLeaving(screen);
  return {
    open: (branch) => {
      if (branch !== undefined) screen.focusBranch = branch;
      void open(screen);
    },
  };
}
