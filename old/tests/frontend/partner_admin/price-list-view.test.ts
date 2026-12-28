/** 협력사 단가표를 보는 일. 판을 고르고, 줄을 눌러 계산 정보를 본다. */

import { beforeEach, describe, expect, it, vi } from 'vitest';
import { need, press, settled, textOf, textsOf } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Server } from '../support/server';
import { enter, leaveBlocked, OLD, openPriceList, panelField, pickRow, PRICE_API, ROW, version } from './screens';

const STATUS = '[data-pl-status]';
const MESSAGE = '[data-pl-message]';
const VERSION = '[data-pl-version]';

let server: Server;

beforeEach(() => {
  server = startServer();
  server.on(`GET ${PRICE_API}`, () => json({ success: true, data: { versions: [version(), OLD], active: version() } }));
  server.on(`GET ${PRICE_API}/1`, () => json({ success: true, data: OLD }));
});

describe('단가표 열기', () => {
  it('지금 쓰는 판을 왼쪽 제품, 오른쪽 옵션으로 나눠 보인다', async () => {
    const root = await openPriceList();
    expect(textsOf(root, `${VERSION} option`)).toEqual(['12월판 (2번째) · 2026-12-01부터 · 지금 쓰는 판', '11월판 (1번째) · 2026-11-01부터']);
    expect(textsOf(root, '[data-pl-side="left"] tbody tr')).toEqual(['여닫이 몰딩자 단가90,000', '슬라이딩자 단가100,000', '화장대 600크기 구간300,000']);
    expect(textsOf(root, '[data-pl-side="right"] tbody tr')).toEqual(['화장대 넘침넘친 만큼20,000', '서랍 추가기본 포함']);
    expect(textOf(root, STATUS)).toBe('지금 쓰는 판 · 시험 관리자 저장');
    expect(textOf(root, '[data-pl-logo]')).toBe('TEST');
  });

  it('저장한 판이 없으면 불러오라는 글만 보이고 편집과 저장은 막힌다', async () => {
    server.on(`GET ${PRICE_API}`, () => json({ success: true, data: { versions: [], active: null } }));
    const root = await openPriceList();
    expect(textOf(root, VERSION)).toBe('저장한 판 없음');
    expect(need(root, '[data-pl-empty]').hidden).toBe(false);
    expect(need<HTMLButtonElement>(root, '[data-pl-edit]').disabled).toBe(true);
    expect(need<HTMLButtonElement>(root, '[data-pl-save-open]').disabled).toBe(true);
  });

  it.each([
    ['인터넷이 끊기면', () => cut, '서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.'],
    ['로그인 화면이 오면', () => page(200), '서버 응답을 읽지 못했습니다. 잠시 뒤 다시 해 주세요.'],
    ['서버가 까닭 없이 거절하면', () => json({ success: false }, 500), '처리하지 못했습니다.'],
    ['서버가 까닭을 알려 주면', () => json({ success: false, error: '협력사를 찾지 못했습니다.' }, 404), '협력사를 찾지 못했습니다.'],
  ])('%s 까닭을 보인다', async (_, reply, text) => {
    server.on(`GET ${PRICE_API}`, reply);
    const root = await openPriceList();
    expect(textOf(root, MESSAGE)).toBe(text);
    expect(need(root, MESSAGE).classList.contains('alert-danger')).toBe(true);
  });
});

describe('제품 분류', () => {
  it('정해 둔 차례로 묶고, 분류가 없는 제품은 맨 뒤 기타에 둔다', async () => {
    const root = await openPriceList();
    expect(textsOf(root, '[data-pl-tree] summary')).toEqual(['붙박이장2개▲▼', '화장대1개▲▼', '기타1개']);
    expect(textsOf(root, '.foms-pl-tree__name')).toEqual(['몰딩 여닫이', '무몰딩 여닫이', '화장대 600', '슬라이딩']);
  });

  it('새로 적은 분류는 기타보다 앞에 온다', async () => {
    const root = await openPriceList();
    await pickRow(root, ROW.small);
    await enter(panelField(root, '분류 — 대분류'), '수납장');
    expect(textsOf(root, '[data-pl-tree] summary')).toEqual(['붙박이장2개▲▼', '수납장1개▲▼', '기타1개']);
  });

  it('아래로 옮기면 차례가 바뀌고 저장하지 않았다고 알린다', async () => {
    const root = await openPriceList();
    await press(root, '[aria-label="붙박이장 아래로"]');
    expect(textsOf(root, '[data-pl-tree] summary')).toEqual(['화장대1개▲▼', '붙박이장2개▲▼', '기타1개']);
    expect(textOf(root, STATUS)).toBe('● 아직 저장하지 않았습니다 — "저장 (새 판)"을 눌러 주세요');
  });
});

describe('계산 정보', () => {
  it('줄을 누르면 오른쪽 칸에 그 줄의 값이 나오고 표에 표시된다', async () => {
    const root = await openPriceList();
    await pickRow(root, ROW.small);
    expect(textOf(root, '[data-pl-panel-body] h2')).toBe(ROW.small);
    expect(panelField(root, '최대 mm').value).toBe('600');
    expect(textsOf(need(root, '[data-pl-panel-body]'), '.foms-pl-cond select:last-of-type option')).toContain(ROW.extra);
    expect(textOf(root, '.is-selected')).toBe('화장대 600크기 구간');
  });

  it('계산 방법을 바꾸면 적을 칸도 바뀌고 표의 표시도 따라간다', async () => {
    const root = await openPriceList();
    await pickRow(root, ROW.sliding);
    await enter(panelField(root, '계산 방법'), 'over');
    expect(panelField(root, '몇 mm마다').value).toBe('100');
    expect(textOf(root, '.is-selected')).toBe('슬라이딩넘친 만큼');
  });

  it('이름이 여럿인 제품은 이름마다 분류를 따로 둘 수 있다', async () => {
    const root = await openPriceList();
    await pickRow(root, ROW.hinged);
    await enter(panelField(root, '"무몰딩 여닫이"만 다른 분류'), '새 분류');
    expect(textsOf(root, '[data-pl-tree] summary')).toEqual(['붙박이장1개▲▼', '화장대1개▲▼', '새 분류1개▲▼', '기타1개']);
  });

  it('협력사 목록에서 감춘 옵션은 체크가 꺼져 있고 금액이 없다고 알린다', async () => {
    const root = await openPriceList();
    await pickRow(root, ROW.drawer);
    expect(need<HTMLInputElement>(root, '[data-pl-panel-body] [type="checkbox"]').checked).toBe(false);
    expect(textOf(root, '.foms-pl-f__note')).toContain('금액이 없어 기본 포함입니다.');
  });
});

describe('판 바꾸기', () => {
  it('옛 판은 볼 수만 있다', async () => {
    const root = await openPriceList();
    await enter(need(root, VERSION), '1');
    expect(textOf(root, STATUS)).toBe('옛 판 — 볼 수만 있음 · 시험 관리자 저장');
    expect(need<HTMLButtonElement>(root, '[data-pl-edit]').disabled).toBe(true);
    await pickRow(root, ROW.sliding);
    expect(panelField(root, '단위').disabled).toBe(true);
  });

  it('고친 것이 있으면 먼저 묻고, 그만두면 보던 판에 머문다', async () => {
    const ask = vi.fn(() => false);
    vi.stubGlobal('confirm', ask);
    const root = await openPriceList();
    await press(root, '[aria-label="붙박이장 아래로"]');
    await enter(need(root, VERSION), '1');
    expect(ask).toHaveBeenCalledWith('저장하지 않은 변경이 사라집니다. 다른 판을 열까요?');
    expect(need<HTMLSelectElement>(root, VERSION).value).toBe('2');
    expect(server.sentTo(`GET ${PRICE_API}/1`)).toEqual([]);
    await settled();
  });

  it('고친 것이 있을 때만 화면을 떠나지 못하게 막는다', async () => {
    const root = await openPriceList();
    expect(leaveBlocked()).toBe(false);
    await press(root, '[aria-label="붙박이장 아래로"]');
    expect(leaveBlocked()).toBe(true);
  });
});
