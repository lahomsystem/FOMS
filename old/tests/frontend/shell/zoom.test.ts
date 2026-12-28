/** 화면 크기 배율. 공용 머리에 적힌 옛 함수를 그대로 꺼내 견준다. */

import { afterEach, expect, it } from 'vitest';
import headHtml from '../../../templates/partials/shared/layout_head.html?raw';
import { pageZoom } from '../../../frontend/shell/zoom';

const page = document.documentElement;
const oldSource = /window\.fomsUiZoom = (function \(\) \{[\s\S]*?\n {6}\});/.exec(headHtml)![1];
const oldZoom = new Function('root', `return ${oldSource}`)(page) as () => number;

afterEach(() => { page.removeAttribute('data-foms-ui-zoom'); });

it.each([
  [null, 1], ['0.8', 0.8], ['1.3', 1.3], ['', 1], ['0', 1], ['-2', 1], ['크게', 1],
])('적힌 배율이 %s 이면 %s 이고, 옛 함수와 같다', (written, zoom) => {
  if (written !== null) page.setAttribute('data-foms-ui-zoom', written);

  expect(pageZoom()).toBe(zoom);
  expect(oldZoom()).toBe(zoom);
});
