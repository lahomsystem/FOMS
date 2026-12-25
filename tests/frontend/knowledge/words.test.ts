/** 관리용 이름을 직원이 읽는 말로 바꾸기 · 카드 아래 한 줄 글 · 사진 주소. */
import { describe, expect, it } from 'vitest';
import { backingText, evidenceHref, waitingText } from '../../../frontend/knowledge/shell/review-view';
import { plain } from '../../../frontend/knowledge/shell/words';

describe('관리용 이름', () => {
  it('아는 이름은 우리말로 바꾸고, 모르는 이름은 관리용 이름이라고만 적는다', () => {
    const names = ['knowledge.search', 'cs.thread.read', 'schema:ProductGroup', 'skos:definition', 'prov:wasQuotedFrom', 'foms:requires',
      'zzz:unknown'];
    expect(names.map(plain)).toEqual(['회사 지식 찾아보기', '상담 글 읽기', '제품 묶음', '뜻풀이', '값을 가져온 곳', '필요한 것', '관리용 이름']);
  });

  it('목록에 없는 회사 이름은 줄표로 비운다', () => {
    expect(['foms:neverListedName', '^foms:neverListedToo', 'zzz:unknown'].map(plain)).toEqual(['—', '—', '관리용 이름']);
  });
});

describe('근거 사진 주소', () => {
  it('사진 근거만 주소가 되고 다른 꼴은 주소가 없다', () => {
    expect(['photo:12/3', 'turn:12', 'photo:../x'].map(evidenceHref)).toEqual(['/cs-agent/turns/12/photos/3', null, null]);
  });
});

describe('카드 아래 한 줄 글', () => {
  it('셀 것이 없으면 빈 글이다', () => {
    expect([backingText({ count: 0, first: null, last: null }), backingText(null), waitingText(0)]).toEqual(['', '', '']);
  });

  it('받침 상담의 수 · 처음과 마지막 날 · 지워진 상담을 적는다', () => {
    expect(backingText({ count: 3, deleted: 1, first: '2026-11-02', last: '2026-11-20' }))
      .toBe('받침 상담 3건 · 처음 2026-11-02 · 마지막 2026-11-20 (지워진 상담 1건 포함)');
    expect(waitingText(2)).toBe('이 지식 근처에서 기다리는 말 2개');
  });
});
