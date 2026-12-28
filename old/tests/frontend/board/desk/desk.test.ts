/** 현황판 PC 거르기와 도면 창 단추. */

import { afterEach, expect, onTestFinished, test, vi } from 'vitest';
import filtersHtml from '../../../../templates/board/filters.html?raw';
import modalsHtml from '../../../../templates/board/modals.html?raw';
import { need, plainHtml } from '../../support/screen';

const FILTERS = ['[name=stage]', '[name=team]', '#f-urgent', '#f-has-alert', '#f-mine'];
const BUTTONS = [
  ['저장', '#erpDraftsmanAssignModal .btn-primary', 'saveDraftsmanAssignment'],
  ['수정 요청 보내기', '#erpDrawingRevisionModal .btn-danger', 'submitDrawingRevision'],
] as const;

const CHOSEN = /\{% if[^%]*%\}(?:selected|checked)\{% endif %\}/g;

/** 셸이 화면을 갈아 끼우는 것처럼, 아무것도 고르지 않은 새 화면을 놓는다. */
function show(html: string): HTMLElement {
  const root = document.createElement('div');
  root.className = 'erp-dashboard-orders';
  root.innerHTML = plainHtml(html.replace(CHOSEN, ''));
  document.body.replaceChildren(root);
  return root;
}

/** 셸은 화면을 열 때마다 스크립트를 처음부터 다시 돌린다. */
async function runScript(): Promise<void> {
  vi.resetModules();
  await import('../../../../frontend/board/main');
}

/** 옛 스크립트가 window 에 거는 함수. */
function hang(name: string): ReturnType<typeof vi.fn> {
  const job = vi.fn();
  Object.assign(window, { [name]: job });
  onTestFinished(() => { Reflect.deleteProperty(window, name); });
  return job;
}

function change(root: HTMLElement, selector: string): void {
  need(root, selector).dispatchEvent(new Event('change', { bubbles: true }));
}

afterEach(() => {
  vi.restoreAllMocks();
  document.body.replaceChildren();
});

test.each(FILTERS)('거르는 칸 %s 을 바꾸면 거르기 줄을 한 번 보낸다', async (selector) => {
  const root = show(filtersHtml);
  const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => undefined);
  const searched = vi.fn();
  need(root, 'form').addEventListener('submit', searched);
  await runScript();
  await runScript();
  change(root, selector);

  expect(submit.mock.contexts).toEqual([need(root, '#erp-filters-form')]);
  expect(searched).not.toHaveBeenCalled();
});

/** 스크립트가 실리기 전에 단계를 고르고 긴급만을 켠다. */
function choseEarly(): HTMLElement {
  const root = show(filtersHtml);
  need<HTMLSelectElement>(root, '[name=stage]').value = '생산';
  need<HTMLInputElement>(root, '#f-urgent').checked = true;
  return root;
}

test('스크립트가 실리기 전에 고른 것도 거르기 줄을 한 번 보낸다', async () => {
  const root = choseEarly();
  const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => undefined);
  await runScript();

  expect(submit.mock.contexts).toEqual([need(root, '#erp-filters-form')]);
});

test.each([['back_forward', 0], ['reload', 0], ['navigate', 1]])('주소로 연 화면(%s)에서 먼저 바뀐 칸은 %i 번 보낸다', async (type, times) => {
  choseEarly();
  const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => undefined);
  vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive');
  vi.spyOn(performance, 'getEntriesByType').mockReturnValue([{ type } as unknown as PerformanceEntry]);
  await runScript();

  expect(submit).toHaveBeenCalledTimes(times);
});

test('찾는 말을 고치는 것만으로는 보내지 않는다', async () => {
  const root = show(filtersHtml);
  const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => undefined);
  await runScript();
  change(root, '[name=q]');

  expect(submit).not.toHaveBeenCalled();
});

test.each(BUTTONS)('%s 단추는 옛 스크립트의 함수를 값 없이 한 번 부른다', async (_name, selector, name) => {
  const root = show(modalsHtml);
  await runScript();
  await runScript();
  const jobs = BUTTONS.map(([, , each]) => [each, hang(each)] as const);
  need(root, selector).click();

  expect(jobs.map(([each, job]) => [each, job.mock.calls])).toEqual(jobs.map(([each]) => [each, each === name ? [[]] : []]));
});

test('옛 스크립트가 아직 실리지 않았으면 눌러도 아무 일이 없다', async () => {
  const root = show(modalsHtml);
  await runScript();

  for (const [, selector] of BUTTONS) expect(() => need(root, selector).click()).not.toThrow();
});

test('화면을 갈아 끼우면 새 화면의 칸과 단추도 한 번씩만 듣는다', async () => {
  const submit = vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(() => undefined);
  const save = hang('saveDraftsmanAssignment');
  show(filtersHtml + modalsHtml);
  await runScript();
  const root = show(filtersHtml + modalsHtml);
  await runScript();
  change(root, '#f-mine');
  need(root, BUTTONS[0][1]).click();

  expect(submit).toHaveBeenCalledTimes(1);
  expect(save).toHaveBeenCalledTimes(1);
});

test('휴대폰처럼 거르기 줄이 없는 화면에서도 창의 단추는 듣는다', async () => {
  const save = hang('saveDraftsmanAssignment');
  const root = show(modalsHtml);
  await runScript();
  need(root, BUTTONS[0][1]).click();

  expect(save).toHaveBeenCalledTimes(1);
});
