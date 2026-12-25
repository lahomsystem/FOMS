/** 문장으로 고치기 화면의 순수 계산 — 뺀 줄 번호와 목록 글. */
import { describe, expect, it } from 'vitest';
import { countText, tagClass, whenText } from '../../../frontend/knowledge/request/list';
import { skipList } from '../../../frontend/knowledge/request/main';

const button = (n: number, on: boolean): Element =>
  ({ getAttribute: (k: string) => (k === 'aria-pressed' ? (on ? 'true' : 'false') : String(n)) }) as unknown as Element;

describe('문장으로 고치기 순수 계산', () => {
  it('뺀 줄 번호와 날짜 · 고친 수 · 꼬리표 글을 만든다', () => {
    expect([skipList([button(3, true), button(1, true), button(2, false)]), whenText('2026-11-18T01:05:00'), whenText(''),
      countText({ applied: 3, pending: 1 }), countText({ lines: 4 }), tagClass({ ready: ['primary', false] }, 'ready'),
      tagClass({}, 'zzz')]).toEqual([[1, 3], '11월 18일 10:05', '', '3건 반영 · 승인 대기 1건', '항목 4건',
      'f-tag f-tag-primary', 'f-tag f-tag-minimal f-tag-primary']);
  });
});
