/** 서버가 주는 것과 같은 꼴의 값을 넣었을 때 새 함수가 옛 함수와 같은 값을 내는지 견준다. */
import { describe, expect, it } from 'vitest';
import { mapElements } from '../../../frontend/knowledge/ontology/map-elements';
import { problemLine } from '../../../frontend/knowledge/shell/problem';
import { oldFunctions } from './old-screen';
import { MAP, MORE_PROBLEMS, PROBLEM_NAMES, PROBLEMS } from './server-words';

const view = oldFunctions('FOMS_BRAIN_VIEW', 'brain-view.js');

describe('서버 값을 넣은 화면 글', () => {
  it.each([...PROBLEMS.map(([problem]) => problem), ...MORE_PROBLEMS])('%s', (problem) => {
    expect(problemLine('막혔어요.', [problem], PROBLEM_NAMES)).toBe(`막혔어요. (${view.problemText!(problem, PROBLEM_NAMES)})`);
  });

  it('유형 지도의 네모와 줄인 선이 같다', () => {
    expect(mapElements(MAP, {})).toEqual(view.mapElements!(MAP, {}));
  });
});
