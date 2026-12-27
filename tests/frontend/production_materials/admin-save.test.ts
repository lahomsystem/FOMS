import { expect, it } from 'vitest';
import type { Material } from '../../../frontend/production_materials/admin/types';
import { API, admin, good, json, material, materials, notJson, offline, refusal } from './admin-screen';
import type { Call, Visit } from './admin-screen';

const SAVED = '저장했어요 · 공장 태블릿에 바로 반영돼요';
const WRITE_HEADERS = '{"Accept":"application/json","Content-Type":"application/json","X-CSRFToken":"시험표시"}';
const writes = (visit: Visit): Call[] => visit.calls.filter((call) => call.method !== 'GET');
const lines = (visit: Visit): Array<string | null> => writes(visit).map((call) => call.body);
const SEEN = '"updated_at":"2026-12-15T16:30:00"';

/** 고친 칸을 그대로 담아 돌려주는 서버. */
function acceptPatch(visit: Visit, id: number): void {
  const now = materials().find((one) => one.id === id) as Material;
  visit.on(`PATCH ${API}/${id}`, (call) => good({
    material: { ...now, ...JSON.parse(call.body as string), updated_at: '2026-12-24T01:00:00', updated_by_name: '시험직원다' },
  })(call));
}

it('이름 · 종류 · 단위를 고치면 바뀐 칸과 보던 때만 보낸다', async () => {
  const visit = await admin(async (page) => {
    acceptPatch(page, 1);
    acceptPatch(page, 2);
    await page.open();
    await page.change('[data-f="name"]', '  19T 시험판 ');
    await page.change('[data-f="category"]', 'ETC');
    await page.change('[data-f="unit"]', '개', 1);
  });
  expect(writes(visit)[0]).toEqual({ method: 'PATCH', url: `${API}/1`, credentials: 'same-origin', headers: WRITE_HEADERS, body: `{${SEEN},"name":"19T 시험판"}` });
  expect(lines(visit).slice(1)).toEqual(['{"updated_at":"2026-12-24T01:00:00","category":"ETC"}', '{"updated_at":null,"unit":"개"}']);
  expect(visit.last).toContain(SAVED);
});

it('칸을 비우거나 그대로 두고 나가면 보내지 않고 원래 값으로 돌린다', async () => {
  const visit = await admin(async (page) => {
    await page.open();
    await page.change('[data-f="name"]', '   ');
    await page.change('[data-f="name"]', ' 18T 시험판 ');
  });
  expect(writes(visit)).toEqual([]);
  expect(visit.last).toContain('18T 시험판/false');
});

it('늘 보이기와 쓰기를 끄고 켜면 그 칸만 보내고, 끈 자재는 맨 아래로 간다', async () => {
  const visit = await admin(async (page) => {
    for (const id of [1, 2, 5]) acceptPatch(page, id);
    await page.open();
    await page.check('.fpm-sw input', 0);
    await page.check('.fpm-sw input', 3);
    await page.check('[data-material-id="5"] .fpm-sw input', 1);
  });
  expect(lines(visit)).toEqual([`{${SEEN},"pinned":false}`, '{"updated_at":null,"active":false}', '{"updated_at":"2026-01-02T03:04:05Z","active":true}']);
  const order = [...visit.last.matchAll(/data-material-id="(\d)"/g)].map((found) => found[1]);
  expect(order).toEqual(['5', '1', '3', '4', '6', '2']);
});

it('모델 번호를 빼거나 Enter 로 더하면 번호 목록을 통째로 보낸다', async () => {
  const visit = await admin(async (page) => {
    acceptPatch(page, 1);
    await page.open();
    await page.press('.fpm-mchip button');
    expect(await page.key('.fpm-addm', ' 시험 A-03 ')).toBe(true);
    expect(await page.key('.fpm-addm', '  ')).toBe(false);
    expect(await page.key('.fpm-addm', '시험', { key: 'a' })).toBe(false);
    expect(await page.key('.fpm-addm', '시험', { key: 'Enter', isComposing: true })).toBe(false);
  });
  expect(lines(visit).map((line) => JSON.parse(line as string).models)).toEqual([['시험 A-02'], ['시험 A-02', '시험 A-03']]);
});

it('자리를 옮기면 바뀐 차례 전부를 보내고, 거른 표에서는 보이는 이웃과 바꾼다', async () => {
  const visit = await admin(async (page) => {
    page.on(`POST ${API}/reorder`, (call) => {
      const ids = JSON.parse(call.body as string).ids as number[];
      return good({ materials: ids.map((id) => materials().find((one) => one.id === id)) })(call);
    });
    await page.open();
    await page.press('.fpm-mini', 1);
    await page.press('.fpm-mini', 0); // 맨 위에서 위로
    await page.press('[data-material-id="4"] .fpm-mini', 1); // 켜진 것의 끝에서 아래로
    await page.press('[data-material-id="6"] .fpm-mini', 0);
    await page.press('#fpmCatFilter button', 1);
    await page.press('[data-material-id="3"] .fpm-mini', 0);
    await page.press('[data-material-id="1"] .fpm-mini', 1);
    page.on(`POST ${API}/reorder`, good({}));
    await page.press('#fpmCatFilter button', 0);
    await page.press('.fpm-mini', 1);
  });
  expect(writes(visit)[0]).toEqual({ method: 'POST', url: `${API}/reorder`, credentials: 'same-origin', headers: WRITE_HEADERS, body: '{"ids":[2,1,3,4,5,6]}' });
  expect(lines(visit).slice(1)).toEqual(['{"ids":[2,1,3,4,6,5]}', '{"ids":[2,3,1,4,6,5]}', '{"ids":[3,2,1,4,6,5]}']);
});

it('직접 적은 자재를 목록에 넣으면 이름과 단위를 보내고 두 목록을 다시 받는다', async () => {
  const visit = await admin(async (page) => {
    page.on(`POST ${API}/promote`, good({}));
    await page.open();
    await page.press('#fpmFreeBody button', 1);
    page.on(`GET ${API}`, offline);
    await page.press('#fpmFreeBody button');
  });
  expect(writes(visit)[0]).toEqual({
    method: 'POST', url: `${API}/promote`, credentials: 'same-origin', headers: WRITE_HEADERS,
    body: '{"name":"시험 본드","unit":"통","category":"ETC","pinned":false}',
  });
  expect(visit.calls.map((call) => call.method).join(' ')).toBe('GET GET POST GET GET POST GET GET');
});

it('새 자재를 넣으면 적은 것을 모두 보내고 폼을 비운다', async () => {
  const visit = await admin(async (page) => {
    page.on(`POST ${API}`, (call) => good({ material: material({ id: 9, sort_order: 15, ...JSON.parse(call.body as string) }) })(call));
    await page.open();
    await page.change('#fpmNfName', ' 시험 새것 ');
    await page.change('#fpmNfCat', 'GLASS');
    await page.change('#fpmNfUnit', 'm');
    await page.change('#fpmNfModels', ' 가-1, ,나-2,');
    await page.check('#fpmNfPin');
    await page.press('#fpmNfAdd');
  });
  expect(writes(visit)).toEqual([{
    method: 'POST', url: API, credentials: 'same-origin', headers: WRITE_HEADERS,
    body: '{"name":"시험 새것","category":"GLASS","unit":"m","models":["가-1","나-2"],"pinned":true}',
  }]);
  expect(visit.last).toContain('\n/false|GLASS/');
});

it('이름이 비었거나 이미 있으면 보내지 않고 알린다', async () => {
  const visit = await admin(async (page) => {
    await page.open();
    await page.press('#fpmNfAdd');
    await page.change('#fpmNfName', '시험 엣지 ');
    await page.press('#fpmNfAdd');
  });
  expect(writes(visit)).toEqual([]);
  expect(visit.last).toContain('같은 이름이 이미 있어요');
});

it('저장을 거절당하면 까닭을 알리고 원래 값으로 돌린다', async () => {
  const cut = () => { throw new TypeError('Failed to fetch'); };
  const answers = [
    [offline, '연결이 끊겼어요'], [cut, '연결이 끊겼어요'], [notJson, '저장하지 못했어요'], [refusal(400, 'BAD', '이름이 너무 길어요'), '이름이 너무 길어요'],
    [refusal(409, 'NAME_DUPLICATE', '겹침'), '같은 이름이 이미 있어요'], [json({ success: true, data: {} }, 500), '저장하지 못했어요'],
    [json('글'), '저장하지 못했어요'], [json({ success: 1, data: '글', error: 3 }), '저장하지 못했어요'],
  ] as const;
  for (const [answer, text] of answers) {
    const visit = await admin(async (page) => {
      page.on(`PATCH ${API}/1`, answer);
      for (const path of ['', '/reorder', '/promote']) page.on(`POST ${API}${path}`, answer);
      await page.open();
      await page.change('[data-f="name"]', '19T 시험판');
      await page.press('.fpm-mini', 1);
      await page.press('#fpmFreeBody button');
      await page.change('#fpmNfName', '시험 새것');
      await page.press('#fpmNfAdd');
    });
    expect(writes(visit)).toHaveLength(4);
    expect(visit.last).toContain(text);
    expect(visit.last).toContain('시험 새것/false');
  }
});

it('다른 사람이 먼저 고쳤으면 알리고 목록을 새로 받는다', async () => {
  const visit = await admin(async (page) => {
    page.on(`PATCH ${API}/1`, refusal(409, 'MATERIAL_CHANGED', '먼저 고침'));
    await page.open();
    page.on(`GET ${API}`, good({ materials: [material({ name: '남이 고친 시험판' })] }));
    await page.change('[data-f="name"]', '19T 시험판');
    page.on(`GET ${API}`, offline);
    await page.change('[data-f="name"]', '20T 시험판');
  });
  expect(visit.calls.map((call) => call.method).join(' ')).toBe('GET GET PATCH GET GET PATCH GET GET');
  expect(visit.shots.join()).toContain('다른 사람이 먼저 고쳤어요. 새로 불러올게요');
});

it('저장하는 동안 누른 것은 버리고, 답이 오면 다시 저장할 수 있다', async () => {
  const visit = await admin(async (page) => {
    let send: () => void = () => undefined;
    page.on(`PATCH ${API}/1`, (call) => new Promise((resolve) => {
      send = () => resolve(good({ material: material({ pinned: false }) })(call));
    }));
    page.on(`PATCH ${API}/2`, good({ material: material({ id: 2 }) }));
    await page.open();
    await page.check('.fpm-sw input', 0);
    await page.check('.fpm-sw input', 3);
    await page.press('.fpm-mini', 1);
    await page.press('#fpmCatFilter button', 2);
    send();
    await page.shot();
    await page.check('.fpm-sw input', 0);
  });
  expect(writes(visit).map((call) => call.url)).toEqual([`${API}/1`, `${API}/2`]);
});

it('위조를 막는 표시가 없는 화면에서는 그 헤더 없이 보낸다', async () => {
  const visit = await admin(async (page) => {
    acceptPatch(page, 1);
    await page.open();
    await page.check('.fpm-sw input');
  }, { token: false });
  expect(writes(visit)[0]?.headers).toBe('{"Accept":"application/json","Content-Type":"application/json"}');
  expect(visit.calls[0]?.headers).toBe('{"Accept":"application/json"}');
});
