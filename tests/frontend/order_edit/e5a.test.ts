// @vitest-environment happy-dom
/** 품목 목록 화면과 규격 고르는 창을 옛 스크립트와 견준다. */
import { afterEach, describe, expect, it } from 'vitest';
import { asPhone, asked, key, later, place, press, put, q, rects, same, watched } from './e5a-both';

const row = (name = '', price = '', w = '', d = '', h = '', spec = true) => `<div class="erp-item-row">
  <input data-erp="product_name" value="${name}"><input data-erp="price" value="${price}"><textarea class="erp-autosize-textarea" data-erp="memo"></textarea>
  ${spec ? `<div class="erp-spec-row"><input data-erp="spec_width" value="${w}"><input data-erp="spec_depth" value="${d}"><input data-erp="spec_height" value="${h}"></div>` : ''}</div>`;
const screen = (rows: string, mobile = false) => `${mobile ? '<div class="erp-order-mobile-form"></div>' : ''}
<div class="erp-items-master-detail-shell">
  <div class="item-rail"><input id="erp-md-rail-search"><div id="erp-md-rail-list"></div><span id="erp-md-rail-count"></span><span id="erp-md-rail-total"></span>
    <button id="erp-md-rail-add-item"></button><button id="erp-md-rail-summary-btn"></button></div>
  <div class="item-detail" data-tall="300"><button id="erp-md-btn-prev"></button><span id="erp-md-nav-pos"></span><button id="erp-md-btn-next"></button>
    <div id="erp-items">${rows}</div></div>
  <span id="erp-items-total">12,000원</span><button id="erp-add-item-btn"></button>
</div>`;
const THREE = row('붙박이장 <"A">', '1,200,000원', '100', '60', '230') + row('  신발장  ', '', '', '40') + row('', '가나다', '', '', '', false);

describe('품목 목록', () => {
  it('목록을 그리고 고르고 거른다', async () => {
    const text = await same(screen(THREE), async (t) => {
      place({ '#erp-md-rail-list': { top: 100, bottom: 200 }, '.rail-item.is-selected': { top: 190, bottom: 230 } });
      press('.rail-item:nth-child(2)'); t.shot('둘째');
      rects['.rail-item.is-selected'] = { top: 60, bottom: 90 };
      press('#erp-md-btn-next'); t.shot('셋째');
      rects['.rail-item.is-selected'] = { top: 110, bottom: 120 };
      press('#erp-md-btn-next'); press('#erp-md-btn-prev'); press('#erp-md-btn-next'); press('#erp-md-btn-next'); t.shot('돌아옴');
      put('#erp-md-rail-search', ' 신발 '); t.shot('거름');
      press('#erp-md-rail-summary-btn');
      q<HTMLButtonElement>('#erp-add-item-btn').addEventListener('click', () => asked.push(['항목 더함']));
      press('#erp-md-rail-add-item');
    });
    expect(text).toContain('항목 요약');
    expect(text).toContain('항목 더함');
    expect(text).toContain('data-erp-autosize-bound');
  });

  it('자판과 남이 부르는 함수', async () => {
    await same(screen(THREE), async (t) => {
      key('ArrowDown'); t.shot('안 눌림');
      key('ArrowDown', { ctrlKey: true }); t.shot('아래');
      key('ArrowUp', { ctrlKey: true }); t.shot('위');
      key('ArrowDown', { ctrlKey: true }, q('[data-erp="product_name"]'));
      key('ArrowDown', { ctrlKey: true }, q('[data-erp="memo"]'));
      key('ArrowDown', { ctrlKey: true }, document);
      t.items().selectItem!(99); t.shot('끝 줄');
      q('#erp-items .erp-item-row:last-child').remove();
      t.items().afterRemove!(1); t.shot('지움');
      t.items().afterRemove!(5);
      q('.item-detail').dataset.tall = '500';
      watched.forEach((seen) => seen()); t.shot('키');
      q('#erp-items-total').textContent = '';
      t.items().syncRailTotal!(); t.shot('합계');
      q('#erp-items').innerHTML = '';
      t.items().afterRemove!(0); t.shot('빔');
      t.items().selectItem!(2); t.items().refresh!();
      asked.push(['켜짐', t.items().isActive!()]);
    });
  });

  it('빈 첫 줄, 휴대폰, 목록 없는 화면, 읽는 중', async () => {
    const empty = await same(screen(row()), (t) => { put('#erp-md-rail-search', 'x'); t.shot('찾음'); });
    expect(empty).toContain('첫 항목을 입력하세요');
    await same(screen(THREE, true), (t) => { t.items().init!(); t.items().refresh!(); asked.push(t.items().isActive!()); key('ArrowDown', { ctrlKey: true }); });
    await same('<div id="erp-items"></div>', (t) => { t.items().init!(); t.items().syncRailHeight!(); });
    await same(screen(THREE), async (t) => {
      t.shot('아직');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      await later();
    }, { loading: true });
  });

  it('화면을 갈아 끼우면 고른 줄은 처음으로, 찾던 글은 남는다', async () => {
    const text = await same(screen(THREE), async (t) => {
      press('.rail-item:nth-child(2)');
      put('#erp-md-rail-search', '신발');
      await t.swap(screen(THREE)); t.shot('갈아 끼움');
      key('ArrowDown', { ctrlKey: true }); t.shot('한 칸만');
      press('#erp-md-btn-next');
      q('.item-detail').dataset.tall = '700';
      watched.forEach((seen) => seen());
    });
    expect(text).toContain('is-filtered-out');
  });
});

const options = [{ value: '', text: '없음' }, { value: 30, text: '30' }];
const groups = [{ label: '묶음 하나', items: [{ value: '1', text: '하나' }] }, { label: '', items: [{ value: '2', text: '둘' }] }, {}];
const ANCHOR = '<div class="scroller" style="overflow-y: auto"><button id="anchor"></button></div>';
const PLACES: [string, Partial<DOMRect>, number][] = [
  ['아래', { top: 100, bottom: 130, left: 20, width: 300 }, 800],
  ['위', { top: 700, bottom: 730, left: 990, width: 100 }, 800],
  ['위 좁음', { top: 200, bottom: 330, left: -5, width: 100 }, 400],
  ['아래 좁음', { top: 30, bottom: 60, left: 20, width: 100 }, 150],
  ['둘 다 좁음', { top: 130, bottom: 150, left: 20, width: 100 }, 260],
  ['가려짐', { top: -40, bottom: -10, left: 20, width: 100 }, 500],
];

describe('규격 하나 고르기', () => {
  it.each(PLACES)('창 자리: %s', async (_, box, height) => {
    for (const zoom of [undefined, 1.25]) {
      await same(ANCHOR, async (t) => {
        window.innerHeight = height;
        window.innerWidth = 1100;
        place({ '#anchor': box });
        t.picker().openSingle!({ anchor: q('#anchor'), topItems: options, groups, current: 30 });
        await later();
      }, { zoom });
    }
  });

  it('고르고 닫고 다시 잡는다', async () => {
    const text = await same(ANCHOR, async (t) => {
      const open = () => t.picker().openSingle!({ title: '폭', anchor: q('#anchor'), current: '2', topItems: options, groups, onPick: (v: unknown) => asked.push(['고름', v]) });
      place({ '#anchor': { top: 100, bottom: 130, left: 20, width: 300 } });
      open(); t.shot('엶');
      press('.wd-cat-group__head'); await later(); t.shot('펼침');
      press('.wd-cat-group__head'); t.shot('접음');
      rects['#anchor'] = { top: 40, bottom: 70, left: 20, width: 300 };
      q('.scroller').dispatchEvent(new Event('scroll')); t.shot('굴림');
      asPhone(true); window.dispatchEvent(new Event('resize')); t.shot('휴대폰');
      asPhone(false); window.dispatchEvent(new Event('resize')); t.shot('큰 화면');
      press('.wd-cat-opt:nth-child(2)'); t.shot('골랐음');
      rects['#anchor'] = { top: 90, bottom: 120, left: 20, width: 300 };
      q('.scroller').dispatchEvent(new Event('scroll'));
      window.dispatchEvent(new Event('resize'));
      open(); key('Enter'); t.shot('남음'); key('Escape'); t.shot('닫음');
      open(); press('.wd-cat-backdrop'); t.shot('바탕');
      open(); press('.wd-cat-panel__close'); t.shot('단추');
      asPhone(true); t.picker().openSingle!(); t.shot('빈 창');
      t.picker().closeSingle!();
    });
    expect(text).toContain('고름');
  });

  it('창이 열린 채 화면을 옮기면 창은 남고 눌린다', async () => {
    const text = await same(ANCHOR, async (t) => {
      t.picker().openSingle!({ anchor: q('#anchor'), topItems: options, onPick: (v: unknown) => asked.push(['고름', v]) });
      await t.swap('<p>다른 화면</p>'); t.shot('옮김');
      press('.wd-cat-opt:nth-child(2)');
    });
    expect(text).toContain('고름');
  });
});

const many = [
  { label: '손잡이', items: [{ key: 'a', label: '검정 손잡이', meta: '3,000', payload: { n: 1 } }, { key: 'b', label: '흰 손잡이', payload: { n: 2 } }] },
  { label: '경첩', items: [{ key: 'c', meta: '댐퍼', payload: { n: 3 } }] },
  {},
];

describe('규격 여러 개 고르기', () => {
  it('고르고 찾고 적용한다', async () => {
    const text = await same('', async (t) => {
      const open = (selectedKeys?: string[]) => t.picker().openMulti!({ groups: many, selectedKeys, onConfirm: (p: unknown) => asked.push(['적용', p]) });
      open(['a', 'zz']); t.shot('엶');
      press('.wd-madd-group:nth-child(2) .wd-madd-group__head'); t.shot('펼침');
      press('.wd-madd-group:nth-child(2) .wd-madd-group__head'); t.shot('접음');
      press('.wd-madd-group:nth-child(2) .wd-madd-opt__cb'); t.shot('체크');
      press('.wd-madd-group:nth-child(1) .wd-madd-opt__cb'); t.shot('해제');
      put('.wd-madd-search-input', ' 댐퍼 '); t.shot('찾음');
      put('.wd-madd-search-input', ''); t.shot('지움');
      press('.wd-madd-btn--primary'); t.shot('적용');
      put('.wd-madd-search-input', '검정');
      open(); press('.wd-madd-opt__cb'); key('Enter'); key('Escape'); t.shot('닫음'); key('Escape');
      open(); press('.wd-madd-backdrop'); t.shot('바탕');
      open(); press('.wd-madd-panel__close'); t.shot('단추');
      asPhone(true); t.picker().openMulti!(); t.shot('빔');
      press('.wd-madd-btn--primary');
      t.picker().closeMulti!();
    });
    expect(text).toContain('등록된 옵션이 없습니다');
  });

  it('창이 열린 채 화면을 옮겨도 고른 것이 남는다', async () => {
    const text = await same('', async (t) => {
      t.picker().openMulti!({ title: '부속', groups: many, onConfirm: (p: unknown) => asked.push(['적용', p]) });
      press('.wd-madd-opt__cb');
      await t.swap('<p>다른 화면</p>'); t.shot('옮김');
      press('.wd-madd-btn--primary');
    });
    expect(text).toContain('적용');
  });
});

afterEach(() => { document.body.innerHTML = ''; });
