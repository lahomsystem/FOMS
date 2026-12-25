import { describe, expect, it } from 'vitest';
import { html, NOTHING } from '../../../frontend/shell/html';

describe('화면 조각 만들기', () => {
  it('값은 글자로만 들어가고 조각은 그대로 이어진다', () => {
    const rows = ['문 <1>', '서랍'].map((name) => html`<li>${name}</li>`);

    expect(html`<ul>${rows}</ul>${NOTHING}${null}${undefined}<b>${3}</b>`.text)
      .toBe('<ul><li>문 &lt;1&gt;</li><li>서랍</li></ul><b>3</b>');
    expect(html`<ul>${[]}</ul>`.text).toBe('<ul></ul>');
  });

  it('글이어야 할 칸에 묶음이나 목록이 들어 있어도 나머지 화면은 그린다', () => {
    const name = { first: '홍길동' } as unknown as string;
    const products = ['문 <1>', '서랍'] as unknown as string;

    expect(html`<b>${name}</b><i>${products}</i><u>끝</u>`.text)
      .toBe('<b>[object Object]</b><i>문 &lt;1&gt;,서랍</i><u>끝</u>');
  });
});
