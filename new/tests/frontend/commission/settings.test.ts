/** 프리랜서 수수료 설정: 옛 스크립트와 새 스크립트에 같은 일을 시키고, 화면과 보낸 요청이 같은지 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, expect, it, vi } from 'vitest';
import { need, plainHtml, press, settled } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';

const API = '/api/admin/sales-freelancers';
const OLD_SCRIPT = readFileSync('static/js/admin/sales-freelancers.js', 'utf8');
const TEMPLATE = readFileSync('templates/commission/settings.html', 'utf8');
const FORM = '[data-sf-form]';
const RATE_FORM = '[data-sf-rate-form]';
const SAVE = `${FORM} [type="submit"]`;
const SAVE_RATE = `${RATE_FORM} [type="submit"]`;
const EDIT = '[data-sf-list] .btn-outline-secondary';

const RATE = { effective_month: '2026-10', lahom_bp: 325, haud_bp: 0, personal_bp: 10000, at: '2026-10-01T09:00:00' };
const PERSON = {
  user_id: 9, match_name: '시험프리', start_month: '2026-10', tax_type: 'WITHHOLD_3_3', active: true,
  name: '시험', username: 'qa_one', user_active: true, current_rate: RATE,
  rates: [RATE, { ...RATE, effective_month: '2026-11', lahom_bp: 5, at: '' }],
};
const SETTINGS = {
  version: 3, tax_types: ['WITHHOLD_3_3', 'VAT_10', 'NONE', 'ODD'],
  freelancers: [PERSON, { ...PERSON, user_id: 13, match_name: '<b>시험하루</b>', tax_type: 'ODD', active: false, user_active: false, username: '', current_rate: null, rates: [] }],
  candidates: [{ user_id: 5, name: '시험영업', username: 'qa_sales' }],
};
const good = (data: object) => json({ success: true, data, error: null });
const bad = (status: number, error: string | null) => json({ success: false, data: null, error }, status);

type Server = ReturnType<typeof startServer>;
type Act = (root: HTMLElement, server: Server) => Promise<void>;

function type(root: HTMLElement, form: string, values: Record<string, string>): void {
  for (const [name, value] of Object.entries(values)) need<HTMLInputElement>(root, `${form} [name="${name}"]`).value = value;
}

/** 화면을 열고 `act` 를 한 뒤, 남은 화면과 칸에 적힌 값과 보낸 요청을 준다. */
async function outcome(run: () => unknown, act: Act, canEdit: boolean, first: () => ReturnType<typeof json>): Promise<unknown> {
  const server = startServer();
  server.on(`GET ${API}`, first);
  document.body.innerHTML = plainHtml(TEMPLATE);
  const root = need(document, '[data-sf-root]');
  root.dataset.apiUrl = API;
  root.dataset.canEdit = canEdit ? '1' : '0';
  if (!canEdit) root.querySelectorAll('form').forEach((form) => form.remove());
  await run();
  await settled();
  await act(root, server);
  await settled();
  const values = Array.from(root.querySelectorAll<HTMLInputElement>('input, select'), (box) => [box.name, box.type === 'checkbox' ? box.checked : box.value]);
  root.removeAttribute('data-started');
  return { html: root.innerHTML.replace(/ class=""/g, ''), values, requests: server.requests };
}

async function expectSame(act: Act, canEdit = true, first = () => good(SETTINGS)): Promise<void> {
  const old = await outcome(() => new Function(OLD_SCRIPT)(), act, canEdit, first);
  vi.resetModules();
  const now = await outcome(() => import('../../../frontend/commission/settings'), act, canEdit, first);
  expect(now).toEqual(old);
}

afterEach(() => { document.body.innerHTML = ''; });

const nothing: Act = async () => undefined;

it('목록과 새로 넣는 칸을 같게 그린다', () => expectSame(nothing));
it('회계 화면은 보기만 한다', () => expectSame((root) => press(root, '[data-sf-list] .btn-link'), false));
it('아무도 없을 때', () => expectSame(nothing, true, () => good({ ...SETTINGS, freelancers: [], candidates: [] })));
it('목록을 못 받았을 때', async () => {
  await expectSame(nothing, true, () => bad(403, '회계팀과 관리자만 볼 수 있어요.'));
  await expectSame(nothing, true, () => page(502));
  await expectSame(nothing, true, () => bad(500, null));
  await expectSame(nothing, true, () => cut);
});

it('요율 이력을 사람마다 본다', () => expectSame(async (root) => {
  await press(root, 'tr:nth-child(2) .btn-link');
  await press(root, 'tr:nth-child(1) .btn-link');
}));

it('덜 적은 칸을 알려 준다', () => expectSame(async (root) => {
  await press(root, SAVE);
  type(root, FORM, { user_id: '5' });
  for (const lahom of ['', '3.255', '100.01', '-1', '가', ' 3.2 ']) {
    type(root, FORM, { lahom });
    await press(root, SAVE);
  }
}));

for (const start_month of ['2026-11', '']) {
  it(`새로 넣는다(시작 달 ${start_month || '없음'})`, () => expectSame(async (root, server) => {
    server.on(`POST ${API}`, () => good({ ...SETTINGS, version: 4, freelancers: [...SETTINGS.freelancers, { ...PERSON, user_id: 5 }] }));
    type(root, FORM, { user_id: '5', match_name: '시험영업', start_month, tax_type: 'NONE', lahom: '3.25', haud: '0', personal: '100' });
    await press(root, SAVE);
  }));
}

it('고치고, 그만두고, 끈다', () => expectSame(async (root, server) => {
  server.on(`POST ${API}`, () => good({ ...SETTINGS, version: 4 }));
  await press(root, `tr:nth-child(2) ${EDIT.split(' ')[1]}`);
  await press(root, '[data-sf-cancel]');
  await press(root, EDIT);
  need<HTMLInputElement>(root, `${FORM} [name="active"]`).checked = false;
  await press(root, SAVE);
}));

it('저장이 거절되면 적던 칸을 그대로 둔다', async () => {
  for (const answer of [bad(409, '그사이 다른 사람이 고쳤어요.'), bad(400, '이름이 겹쳐요.'), page(500), cut]) {
    await expectSame(async (root, server) => {
      server.on(`POST ${API}`, () => answer);
      await press(root, EDIT);
      type(root, FORM, { match_name: '적던 이름' });
      await press(root, SAVE);
    });
  }
});

it('요율을 바꾼다', () => expectSame(async (root, server) => {
  server.on(`POST ${API}/9/rates`, () => good({ ...SETTINGS, version: 4 }));
  await press(root, SAVE_RATE);
  await press(root, '[data-sf-list] .btn-link');
  await press(root, SAVE_RATE);
  type(root, RATE_FORM, { effective_month: '2027-01', lahom: '4', haud: '가', personal: '6' });
  await press(root, SAVE_RATE);
  type(root, RATE_FORM, { haud: '5.5' });
  await press(root, SAVE_RATE);
}));

it('요율 저장이 거절되면 까닭을 보이고 목록을 다시 받는다', () => expectSame(async (root, server) => {
  server.on(`POST ${API}/9/rates`, () => bad(409, '그사이 다른 사람이 고쳤어요.'));
  await press(root, '[data-sf-list] .btn-link');
  type(root, RATE_FORM, { effective_month: '2027-01', lahom: '4', haud: '5', personal: '6' });
  await press(root, SAVE_RATE);
}));
