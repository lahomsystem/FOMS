import { afterEach, describe, expect, it } from 'vitest';
import oldText from '../../../static/js/foms/as-kind-toggle.js?raw';
import { both, clean, click, win } from './pieces_pair';
import { fresh, page } from './pieces_d_pair';

const load = () => import('../../../frontend/frame/pieces/as-kind-toggle');

const GROUP = (extra: string) => `<div class="foms-as-kind" ${extra}><button data-as-kind="" aria-pressed="true">사진</button><button data-as-kind="drawing" aria-pressed="false"><i>도면</i></button></div>`;
const SCREEN = `<div id="outer"><span id="near">곁</span>${GROUP('id="one"')}</div>
<select id="cat"><option value="">-</option><option value="as">AS</option></select>
<div id="linked">${GROUP('data-as-kind-category-select="cat"')}</div>${GROUP('data-as-kind-category-select="none" id="lost"')}<p id="alone">없음</p><input id="text">`;

const prepare = () => { fresh(); document.body.innerHTML = SCREEN; };

const values = () => ['one', 'outer', 'near', 'linked', 'alone', 'nothing', null, document.getElementById('near')].map((root) => win.fomsAsKindValue(root));

describe('AS 첨부 두 칸 단추', () => {
  afterEach(clean);

  it('누른 칸을 돌려주고 분류에 따라 보인다', async () => {
    const [before, after] = await both(oldText, load, prepare, () => {
      const seen: unknown[] = [page(), values()];
      click('#one i');
      click('#linked i');
      click('#alone');
      seen.push(page(), values());
      const select = document.querySelector<HTMLSelectElement>('#cat')!;
      select.value = 'as';
      document.getElementById('text')!.dispatchEvent(new Event('change', { bubbles: true }));
      seen.push(page());
      select.dispatchEvent(new Event('change', { bubbles: true }));
      seen.push(page(), values());
      select.value = '';
      document.dispatchEvent(new Event('focusin'));
      seen.push(page());
      select.value = 'as';
      document.dispatchEvent(new Event('DOMContentLoaded'));
      seen.push(page());
      return seen;
    });
    expect(after).toEqual(before);
    expect(JSON.stringify(after)).toContain('drawing');
  });
});
