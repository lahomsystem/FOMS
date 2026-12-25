/** 서버가 주는 것과 같은 꼴의 값 — 저장을 거절한 까닭의 글, 유형 지도의 줄인 선. */
import { describe, expect, it } from 'vitest';
import { mapElements } from '../../../frontend/knowledge/ontology/map-elements';
import { problemLine } from '../../../frontend/knowledge/shell/problem';
import { MAP, PROBLEM_NAMES, PROBLEMS } from './server-words';

describe('저장을 거절한 까닭', () => {
  it.each(PROBLEMS)('%s', (problem, words) => {
    expect(problemLine('막혔어요.', [problem], PROBLEM_NAMES)).toBe(`막혔어요. (${words})`);
  });

  it('까닭이 없으면 글만, 여럿이면 칸 이름과 함께 잇는다', () => {
    expect(problemLine('막혔어요.', [], PROBLEM_NAMES)).toBe('막혔어요.');
    expect(problemLine('막혔어요.', ['ack: 꼭 있어야 한다', 'after: 꼭 있어야 한다'], PROBLEM_NAMES))
      .toBe('막혔어요. (경고를 보고 그대로 저장: 꼭 있어야 합니다, 수정 내용: 꼭 있어야 합니다)');
  });
});

describe('유형 지도의 선', () => {
  const lines = (kind: string): string[] => mapElements({ ...MAP, links: MAP.links!.filter((link) => link.kind === kind) }, {})
    .filter((one) => one.group === 'edges').map((one) => `${one.data.source}>${one.data.target}`);

  it('묶음의 유형이 다 이어지면 묶음끼리 선 하나로 줄인다', () => {
    expect(lines('about')).toEqual(['g:agent_work>g:common', 'g:agent_work>g:cs', 'g:agent_work>g:drawing']);
  });

  it('묶음을 다 덮지 못한 유형은 유형으로 남긴다', () => {
    expect(lines('copy_in')).toEqual(['g:common>g:external_copy', 'g:common>t:template']);
    expect(lines('supersedes')).toEqual(['t:owner_decision>g:common', 't:owner_decision>g:cs', 't:owner_decision>g:drawing']);
  });
});
