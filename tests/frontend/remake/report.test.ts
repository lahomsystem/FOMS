/** 폰 시공 화면의 재시공 접수 창. */
import { expect, test } from 'vitest';
import old from '../../../static/js/construction/foms-remake-report.js?raw';
import sheet from '../../../templates/remake/report_sheet.html?raw';
import { need, plainHtml } from '../support/screen';
import { type Answer, choose, click, didOf, type Log, ok, press, same, type Scene, type Screen, sentOf, together, write } from './remake-screen';

const screen: Screen = {
  html: `<button id="open" data-remake-open="7">접수</button><a href="#" id="other" data-remake-open="8 /9"><i>접수</i></a>
    <button id="none" data-remake-open="">접수</button><p id="outside">바깥</p>${plainHtml(sheet)}`,
  old,
  fresh: () => import('../../../frontend/remake/report/main'),
  mark: '__FOMS_REMAKE_REPORT_BOUND',
};
const report = (scene: Scene) => same(screen, scene);

const ITEMS = [{ ref: 'a1', name: '문짝', spec: '10 x 20 x 3' }, { ref: 22, name: '<b>서랍</b>', spec: '' }, { ref: 'c', name: null }];
const FORM = ok({ items: ITEMS });
const photo = (name = '사진.jpg', type = 'image/jpeg') => new File(['x'], name, { type });
const FILE = '[data-remake-file]';
const pick = click('[data-remake-item]');
const reason = click('[data-remake-reason="make"]');
const submit = click('[data-remake-act="submit"]');
const message = () => need(document, '[data-remake-msg]').textContent;

/** 사진 올리는 공용 함수. 답을 차례대로 내고, 'break' 면 던진다. */
const uploads = (...all: unknown[]) => (log: Log) => {
  const answers = [...all];
  const upload = async (options: { files: File[] }) => {
    log.push(['upload', { ...options, files: options.files.map((file) => file.name) }]);
    const answer = answers.shift();
    if (answer === 'break') throw new Error('못 올림');
    return answer;
  };
  return { fomsUploadOrderAttachmentsBatch: upload };
};

test('열면 장 목록을 그리고, 닫기 · 바깥 · Escape 로 닫으면 연 단추로 돌아간다', async () => {
  const seen = await report({
    answers: [FORM, FORM, FORM],
    steps: [
      press('Escape'), click('#open'), click('[data-remake-act="close"]'),
      click('#other i'), click('[data-remake-sheet]'),
      click('#open'), click('.fld-rm-sheet__title'), press('a'), press('Escape'), press('Escape'), click('#none'),
    ],
  });
  expect(sentOf(seen).map((sent) => (sent as string[])[0])).toEqual([
    '/api/orders/7/remake/form', '/api/orders/8%20%2F9/remake/form', '/api/orders/7/remake/form']);
  expect(need(document, '[data-remake-items]').textContent).toBe('문짝 (10 × 20 × 3)<b>서랍</b>');
  expect(need(document, '[data-remake-sheet]').hidden).toBe(true);
});

test.each<[string, Answer, string]>([
  ['거절', [403, { success: false, error: '볼 수 없습니다' }], '볼 수 없습니다'],
  ['message 가 먼저', [400, { success: false, error: '뒤', message: '앞' }], '앞'],
  ['까닭 없음', [500, { success: false }], '접수하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
  ['JSON 아님', [502, '<html>'], '접수하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
  ['success 없음', [200, { data: {} }], '접수하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
  ['끊김', 'cut', '인터넷 연결을 확인해 주세요.'],
  ['장이 없음', ok({ items: [] }), ''],
  ['data 가 비어 있음', ok(null), ''],
])('목록을 못 받은 답: %s', async (_name, answer, text) => {
  await report({ answers: [answer], steps: [click('#open')] });
  expect(need(document, '[data-remake-items]').textContent).toBe('이 주문에 고를 장이 없습니다.');
  expect(message()).toBe(text);
});

test('답을 기다리는 사이 다른 주문을 열거나 닫으면 늦게 온 답은 그리지 않는다', async () => {
  await report({ answers: [ok({ items: [ITEMS[0]] }), FORM, FORM], steps: [
    together(click('#open'), click('#other')), click('[data-remake-act="close"]'),
    together(click('#open'), press('Escape'))] });
});

test('장과 까닭을 골라야 보낼 수 있고, 같은 내용을 다시 보내면 같은 열쇠를 쓴다', async () => {
  const no: Answer = [409, { success: false, error: '이미 접수됨' }];
  const seen = await report({
    answers: [FORM, no, no, no, no, no, no, ok()],
    steps: [
      click('#open'), submit, pick, reason, pick, submit, pick, click('[data-remake-rest="0"]'),
      submit, submit, write('[data-remake-note]', '  모서리가 깨짐  '), submit,
      click('[data-remake-reason="unknown"]'), submit, click('[data-remake-rest="1"]'), submit,
      choose(FILE, [photo()]), click('.fld-rm-photo__del'), submit, together(submit, submit),
    ],
  });
  const bodies = sentOf(seen).slice(1).map((sent) => (sent as [string, Record<string, unknown>])[1]);
  expect(bodies[0]).toMatchObject({ item_refs: ['a1'], reason: 'make', note: '', photo_ids: [], rest_installed: false });
  expect(bodies[2]).toMatchObject({ note: '모서리가 깨짐' });
  const keys = bodies.map((body) => body.idempotency_key);
  expect(keys[1]).toBe(keys[0]);
  expect(keys[6]).toBe(keys[5]);
  expect(new Set(keys).size).toBe(5);
  expect(didOf(seen, 'reload')).toEqual(['done']);
});

test('잠긴 단추를 억지로 눌러도 무엇이 빠졌는지 알린다', async () => {
  const force: () => void = () => {
    const button = need<HTMLButtonElement>(document, '[data-remake-act="submit"]');
    button.disabled = false;
    button.click();
  };
  await report({ answers: [FORM], steps: [click('#open'), force, pick, force, reason] });
  expect(message()).toBe('');
});

test('사진은 먼저 올리고 올라간 번호만 접수에 묶는다', async () => {
  const seen = await report({
    globals: uploads({ results: [{ success: true, attachment: { id: 31 } }, { success: true, attachment: { id: 0 } }] }),
    answers: [FORM, ok()],
    steps: [
      click('#open'), pick, reason, click(FILE), choose(FILE, [photo(), photo('영상.mp4', 'video/mp4'), photo('모름', '')]),
      click('.fld-rm-photo__del'), submit],
  });
  expect(didOf(seen, 'upload')).toEqual([{
    orderId: '7', files: ['영상.mp4', '모름'], folder: 'orders/7/attachments', category: 'construction', sortOrders: [0, 1], useDirectUpload: true }]);
  expect(sentOf(seen)[1]).toMatchObject(['/api/orders/7/remake', { photo_ids: [31, 0] }]);
  expect(didOf(seen, 'drop url')).toEqual(['blob:1']);
});

test.each<[string, unknown]>([
  ['던짐', 'break'], ['답 없음', null], ['results 없음', {}],
  ['하나만 올라감', { results: [{ success: true, attachment: { id: 1 } }, { success: false }] }],
  ['번호 없음', { results: [{ success: true, attachment: {} }, null] }],
])('사진을 다 못 올리면 접수하지 않고 몇 장인지 알린다: %s', async (_name, answer) => {
  const seen = await report({
    globals: uploads(answer), answers: [FORM], steps: [click('#open'), pick, reason, choose(FILE, [photo(), photo()]), submit] });
  expect(sentOf(seen)).toHaveLength(1);
  expect(message()).toMatch(/^사진 [12]장을 올리지 못했습니다/);
});

test('올리는 스크립트가 없으면 모두 못 올린 것으로 센다', async () => {
  await report({ answers: [FORM], steps: [click('#open'), pick, reason, choose(FILE, [photo()]), submit, click('[data-remake-act="close"]')] });
});

test('사진 칸을 누르면 공용 함수가 칸을 준비한다', async () => {
  const seen = await report({
    globals: (log) => ({ fomsPrepAsPhotoInput: (input: Element) => { log.push(['prepare', input.hasAttribute('data-foms-no-capture')]); } }),
    answers: [FORM], steps: [click('#open'), click(FILE)] });
  expect(didOf(seen, 'prepare')).toEqual([true]);
});

test('두 번 실려도 한 번만 묶이고, 창이 없는 화면에서는 아무 일도 없다', async () => {
  const seen = await report({ twice: true, answers: [FORM], steps: [click('#open')] });
  expect(seen.log.filter(([kind]) => kind === 'listen')).toHaveLength(4);
  await same({ ...screen, html: '<button id="open" data-remake-open="7">접수</button>' }, { steps: [click('#open'), press('Escape')] });
});
