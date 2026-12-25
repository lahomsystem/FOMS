/** 고르기 카드의 조사 — 따옴표 · 괄호 같은 끝 글자는 건너뛰고 숫자는 읽는 소리를 따른다. */
import { describe, expect, it } from 'vitest';
import { josa } from '../../../frontend/knowledge/inbox/linkpick';

describe('조사', () => {
  it('글자가 아닌 끝은 건너뛰고 숫자는 읽는 소리를 따른다', () => {
    expect(josa('월~토', 'ro')).toBe('로');
    expect(josa("월~토'", 'ro')).toBe('로');
    expect(josa('설치 가능 요일)', 'i')).toBe('이');
    expect(josa('김치 (', 'eul')).toBe('를');
    expect(josa('3', 'ro')).toBe('으로');
    expect(josa("6'", 'ro')).toBe('으로');
    expect(josa('8', 'ro')).toBe('로');
    expect(josa('5', 'i')).toBe('가');
  });
});
