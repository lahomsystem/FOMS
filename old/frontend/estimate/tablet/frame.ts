/** 태블릿 화면의 틀: 위 막대 · 적는 판 · 아래 막대 · 오른쪽 견적 칸 · 저장된 견적 서랍. */
import { type Html, html, setHtml } from '../../shell/html';
import { make } from './parts';

const topbar = html`
  <span class="wdc2-topbar__title">WD 계산기</span>
  <div class="wdc2-topbar__cust" data-slot="cust"></div>
  <div class="wdc2-topbar__grow"></div>
  <button type="button" class="wdc2-topbar__search" aria-expanded="false"><i class="fas fa-search" aria-hidden="true"></i> <span>견적 검색</span></button>
  <div class="wdc2-topbar__settings" data-slot="settings"></div>`;

/** 적는 판의 한 덩이. `name` 은 그 덩이에 붙은 자리와 단추의 이름이다. */
function section(name: string, title: string, head: Html | string, buttons: Html): Html {
  return html`
    <section class="wdc2-sec wdc2-sec--${name}">
      <div class="wdc2-sec__hd"><span class="wdc2-sec__t">${title}</span><span class="wdc2-sec__c" data-slot="${name}count"></span></div>
      ${head}
      <div class="wdc2-${name}grid" data-slot="${name}grid"></div>
      <div class="wdc2-addrow">${buttons}</div>
    </section>`;
}

const baseHead = html`
  <div class="wdc2-colhead wdc2-colhead--base">
    <span>모드</span><span>제품 구성</span><span class="r">W (mm)</span><span class="r">단가</span><span></span>
  </div>`;

const strip = html`
  <div class="wdc2-strip">
    <div class="wdc2-pill">
      <span class="wdc2-pill__l">할인</span><span class="wdc2-pill__sign">−</span>
      <div class="wdc2-pill__field" data-slot="disc"></div>
    </div>
    <div class="wdc2-pill">
      <span class="wdc2-pill__l">배송비</span><span class="wdc2-pill__sign wdc2-pill__sign--plus">＋</span>
      <div class="wdc2-pill__field" data-slot="shipcost"></div>
      <div class="wdc2-pill__chk" data-slot="shipincl"></div>
    </div>
  </div>`;

const sheet = html`
  ${section('base', '기본 구성', baseHead, html`
    <button type="button" class="wdc2-addrow__a" data-add="base">＋ 구성 추가</button>
    <button type="button" class="wdc2-addrow__a wdc2-addrow__a--mine" data-add="mine">✎ CUSTOM 추가</button>`)}
  ${section('opt', '추가 옵션', '', html`<button type="button" class="wdc2-addrow__a" data-add="opt">＋ 옵션 추가</button>`)}
  ${section('note', '비고', '', html`<button type="button" class="wdc2-addrow__a" data-add="note">＋ 비고 추가</button>`)}
  ${strip}`;

const actionBar = html`
  <div class="wdc2-abar__total">
    <span class="wdc2-abar__label">최종 견적</span>
    <span class="wdc2-abar__row"><span class="wdc2-abar__val" data-slot="final">0원</span><span class="wdc2-abar__live">실시간 · 할인/배송 반영</span></span>
  </div>
  <div class="wdc2-abar__grow"></div>
  <button type="button" class="wdc2-abar__add" data-add-estimate>진행 견적에 추가 <span aria-hidden="true">→</span></button>`;

const current = html`
  <div class="wdc2-panel__cur">
    <div class="wdc2-panel__curhd"><span class="wdc2-dot"></span><b>현재 견적</b></div>
    <div class="wdc2-bl"><span>기본 구성 <span data-slot="curbasecnt"></span></span><b data-slot="baseval">0원</b></div>
    <div class="wdc2-bl"><span>추가 옵션 <span data-slot="curoptcnt"></span></span><b data-slot="optval">+0원</b></div>
    <div class="wdc2-bl wdc2-bl--minus"><span>할인</span><b data-slot="discval">−0원</b></div>
    <div class="wdc2-bl"><span>배송비 <span class="wdc2-mut" data-slot="shipnote"></span></span><b data-slot="shipval">+0원</b></div>
    <div class="wdc2-bl wdc2-bl--total"><span>최종 견적</span><b data-slot="curtotal">0원</b></div>
  </div>`;

const panel = html`
  ${current}
  <div class="wdc2-panel__list">
    <div class="wdc2-panel__lh"><b>진행 견적</b><span class="wdc2-panel__cnt" data-slot="listcount"></span><span class="wdc2-panel__grow"></span><span class="wdc2-panel__toggle" data-slot="unittoggle"></span></div>
    <div class="wdc2-panel__body" data-slot="est"><div class="wdc2-qcards"></div></div>
  </div>
  <div class="wdc2-panel__foot">
    <div class="wdc2-panel__sum"><span class="wdc2-panel__suml">전체 합계 <span data-slot="footcount"></span></span><span class="wdc2-panel__sumv" data-slot="alltotal">0원</span></div>
    <div class="wdc2-panel__btns">
      <button type="button" class="wdc2-panel__new" data-reset>새 견적</button>
      <button type="button" class="wdc2-panel__save" data-save>전체 저장</button>
    </div>
  </div>`;

const drawer = html`
  <div class="wdc2-saved-overlay__hd"><b>저장된 견적</b><button type="button" class="wdc2-saved-overlay__close" aria-label="닫기">✕</button></div>
  <div class="wdc2-saved-overlay__body" data-slot="saved"></div>`;

function box(tag: 'div' | 'aside', className: string, content: Html): HTMLElement {
  const made = make(tag, className);
  setHtml(made, content);
  return made;
}

/** 틀은 한 번만 만들고, 화면을 돌리면 CSS 가 감춘다. */
export function buildFrame(shell: HTMLElement, main: HTMLElement): void {
  main.prepend(box('div', 'wdc2-topbar', topbar));
  main.append(box('div', 'wdc2-sheet', sheet));
  // 아래 막대는 본문 기둥 안에 둔다. 화면에 띄우면 왼쪽 메뉴와 겹친다.
  (main.closest('.wdcalculator-main-column') ?? shell).append(box('div', 'wdc2-abar', actionBar));
  const backdrop = make('div', 'wdc2-saved-backdrop');
  backdrop.hidden = true;
  shell.append(box('aside', 'wdc2-panel', panel), box('aside', 'wdc2-saved-overlay', drawer), backdrop);
}
