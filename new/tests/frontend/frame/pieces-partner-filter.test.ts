import { afterEach, describe, expect, it } from 'vitest';
import oldText from '../../../static/js/foms/partner-order-filter.js?raw';
import { both, clean, click, win } from './pieces_pair';
import { fresh, page } from './pieces_d_pair';

const load = () => import('../../../frontend/frame/pieces/partner-filter');

const SCREEN = `<header class="layout-header"><button id="global-partner-filter-btn">협력사</button>
<a data-foms-partner-choice="all" class="active" href="#">전체</a><a data-foms-partner-choice="한&샘" href="#"><b>한샘</b></a></header>
<button data-foms-partner-open><i>열기</i></button><p id="x">딴 것</p>`;

let log: unknown[] = [];

function prepare(url: string): void {
  fresh();
  log = [];
  window.history.replaceState(null, '', url);
  document.body.innerHTML = SCREEN;
  win.bootstrap = { Offcanvas: { getOrCreateInstance: (sheet: Element) => ({ show: () => { log.push(['show', sheet.id]); } }) } };
}

const stop = (event: Event) => { if ((event.target as Element).closest('a')) event.preventDefault(); };

describe('협력사 고르기', () => {
  afterEach(() => { document.removeEventListener('click', stop); clean(); });

  it.each([
    '/erp/as?page=3&q=%ED%95%9C&view=a&order=1&focus_order=2&mobile_chunk=1&from_history=1&from_dashboard=1&partner_org=old',
    '/', '/erp/history/', '/erp/history', '/wdcalculator?q=1',
  ])('%s 에서 링크를 지금 주소로 고친다', async (url) => {
    const [before, after] = await both(oldText, load, () => prepare(url), () => {
      document.addEventListener('click', stop);
      const seen: unknown[] = [page()];
      document.getElementById('x')!.dispatchEvent(new Event('show.bs.dropdown', { bubbles: true }));
      click('#x');
      seen.push(page());
      document.getElementById('global-partner-filter-btn')!.dispatchEvent(new Event('show.bs.dropdown', { bubbles: true }));
      seen.push(page());
      window.history.replaceState(null, '', '/erp/shipment?day=2');
      click('[data-foms-partner-choice="all"]');
      seen.push(page());
      click('[data-foms-partner-open] i');
      click('[data-foms-partner-open] i');
      seen.push(page(), [...log]);
      return seen;
    });
    expect(after).toEqual(before);
    expect(JSON.stringify(after)).toContain('협력사 주문 보기');
  });
});
