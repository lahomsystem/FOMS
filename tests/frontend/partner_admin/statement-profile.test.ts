/** 거래명세서 양식을 채우고 저장하는 일. */

import { beforeEach, describe, expect, it } from 'vitest';
import { need, textOf, textsOf } from '../support/screen';
import { cut, json, page, startServer } from '../support/server';
import type { Server } from '../support/server';
import { enter, openProfile, PROFILE_API, submit } from './screens';

const READ = `GET ${PROFILE_API}`;
const SAVE = `POST ${PROFILE_API}`;

const PROFILE = {
  version: 4,
  fields: { supplier: [['name', '상호', 40, false], ['accounts', '입금 계좌', 400, true]], receiver: [['ceo', '대표자', 20, false]] },
  supplier: { name: '시험 가구' }, receiver: { ceo: '시험 대표' },
  org: { name: '시험협력사 가', biz_reg_no: '' },
};

let server: Server;

beforeEach(() => {
  server = startServer();
  server.on(READ, () => json({ success: true, data: PROFILE }));
});

describe('거래명세서 양식', () => {
  it('서버가 알려 준 칸을 차례대로 그린다', async () => {
    const root = await openProfile();
    expect(textsOf(root, 'label')).toEqual(['상호', '입금 계좌', '대표자']);
    expect(need<HTMLInputElement>(root, '[name="supplier.name"]').value).toBe('시험 가구');
    expect(need<HTMLInputElement>(root, '[name="supplier.name"]').maxLength).toBe(40);
    expect(need(root, '[name="supplier.accounts"]').tagName).toBe('TEXTAREA');
    expect(textOf(root, '[data-sp-org]')).toBe('상호 · 등록번호는 협력사 정보를 씁니다: 시험협력사 가 · 등록번호 없음(협력사 관리에서 넣어 주세요)');
  });

  it('적은 값과 받아 온 번호를 보내고, 다음에는 새 번호로 보낸다', async () => {
    server.on(SAVE, () => json({ success: true, data: { ...PROFILE, version: 5, supplier: { name: '새 상호' } } }));
    const root = await openProfile();
    await enter(need(root, '[name="supplier.name"]'), '새 상호');
    await submit(root, 'form');
    expect(textOf(root, '[data-sp-status]')).toBe('✓ 저장했습니다.');
    await submit(root, 'form');
    expect(server.sentTo(SAVE).map(({ body }) => body)).toEqual([4, 5].map((version) => (
      { supplier: { name: '새 상호', accounts: '' }, receiver: { ceo: '시험 대표' }, version }
    )));
  });

  it.each([
    ['그사이 다른 사람이 고쳤으면', () => json({ success: false, error: '다른 사람이 먼저 고쳤습니다.' }, 409), '다른 사람이 먼저 고쳤습니다.'],
    ['인터넷이 끊기면', () => cut, '서버에 닿지 못했습니다. 인터넷 연결을 확인해 주세요.'],
    ['로그인 화면이 오면', () => page(200), '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ])('%s 까닭을 보이고 적던 값을 그대로 둔다', async (_, reply, text) => {
    server.on(SAVE, reply);
    const root = await openProfile();
    await enter(need(root, '[name="receiver.ceo"]'), '적던 값');
    await submit(root, 'form');
    expect(textOf(root, '[data-sp-status]')).toBe(text);
    expect(need<HTMLInputElement>(root, '[name="receiver.ceo"]').value).toBe('적던 값');
  });
});
