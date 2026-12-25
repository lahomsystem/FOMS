/** 지도 제목의 글이 고른 것을 따라 바뀌는지 본다. */
import { expect, it } from 'vitest';
import { updateHeaderTitle } from '../../../frontend/site_map/page/filters';
import { need } from '../support/screen';

it('그림과 글 사이를 한 칸 띄우고, 담당자와 찾는 말을 글자로만 붙인다', () => {
  document.body.innerHTML = '<h5 class="header-title"></h5>';
  updateHeaderTitle({ date: '2026-12-16', status: 'ALL', manager: '홍길동', search: '<b>서울</b>' });
  const title = need(document, '.header-title');
  expect(title.innerHTML).toMatch(/^<i class="fas fa-map-marked-alt"><\/i> \S/);
  expect(title.textContent).toContain(' / 담당자: 홍길동 / 검색: "<b>서울</b>"');
  expect(title.querySelector('b')).toBeNull();
});
