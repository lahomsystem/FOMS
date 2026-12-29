/** PC 가운데 칸: 고른 집 하나의 사진 · 사인 · 메모. */
import { asOpenBadge } from './cards';
import { detailTop, factRows, memoBox, orderFacts, settlementButton } from './lib/detail';
import { html, type Html } from '../shell/html';
import { asText, isAsDone, isConstructionDone, photosOf } from './lib/orders';
import { groupedPhotos } from './lib/photo-groups';
import { AS_OPEN_CHIP, emptyNote, photoButton, thumbInner } from './lib/parts';
import { state } from './lib/state';
import type { Order, Photo, PhotoKind } from './lib/types';
import { remakeChip } from './remake';

export function orderDetail(order: Order, kind: PhotoKind): Html {
  const isAs = kind === 'as';
  const { day, workers, sales, items } = orderFacts(order, isAs);
  // 시공을 끝낸 뒤 AS 가 접수된 집은 시공 사진도 함께 보인다.
  const constructionPhotos = isAs && isConstructionDone(order) ? photosOf(order, 'construction') : [];
  return html`
    ${detailTop(statusChip(order, isAs), order.customer_name, `#${order.id}`, order.id)}
    <dl class="foms-cmp-facts">${factRows([day, workers, sales, items])}</dl>
    ${photoBlock(order, kind, photosOf(order, kind))}
    ${constructionPhotos.length ? photoBlock(order, 'construction', constructionPhotos) : ''}
    <div class="foms-cmp-memos${isAs ? ' is-two' : ''}">
      ${isAs ? memoBox('고칠 것', asText(order), '적힌 내용이 없습니다')
        : [signCell(order), memoBox('기사님이 남긴 말', order.completion_note, '없음')]}
      ${memoBox('못 끝낸 것', order.remaining_summary, '없음')}
    </div>
    <div class="foms-cmp-detail__actions">
      <button type="button" class="foms-cmp-btn is-as" data-cmp-as="${order.id}">AS 접수</button>
      ${state.canFinance ? settlementButton(order.id, ' is-push') : ''}
    </div>`;
}

function statusChip(order: Order, isAs: boolean): Html {
  if (isAs) return isAsDone(order) ? html`<span class="foms-cmp-chip">AS 끝</span>` : AS_OPEN_CHIP;
  if (order.remake) return remakeChip(order);
  return html`<span class="foms-cmp-chip">완료</span>${asOpenBadge(order)}`;
}

function photoBlock(order: Order, kind: PhotoKind, photos: readonly Photo[]): Html {
  const thumbs = (part: readonly Photo[], from: number): Html => html`<div class="foms-cmp-thumbs">${part.map((photo, i) => photoButton({
    orderId: order.id, kind, index: from + i, label: `사진 ${from + i + 1} 크게 보기`, inner: thumbInner(photo),
  }))}</div>`;
  const groups = kind === 'construction' ? groupedPhotos(order, photos, thumbs) : [];
  const flat = photos.length ? thumbs(photos, 0) : emptyNote('올라온 사진이 없습니다');
  return html`<div class="foms-cmp-photos">
    <div class="foms-cmp-photos__label">${kind === 'as' ? 'AS 사진' : '시공 사진'} ${photos.length}장 <span>· 누르면 화면 가득 크게</span></div>
    ${groups.length ? groups : flat}
  </div>`;
}

/** 사인은 사진 창에서 시공 사진 바로 뒤에 있다. */
function signCell(order: Order): Html {
  const sign = order.signature;
  const box = sign?.view_url
    ? html`<button type="button" class="foms-cmp-signbox is-sign" data-cmp-view="${order.id}" data-kind="construction"
        data-index="${photosOf(order, 'construction').length}" aria-label="고객 사인 크게 보기">
        <img src="${sign.small_url || sign.view_url}" alt="" loading="lazy">
      </button>`
    : html`<div class="foms-cmp-signbox is-none">없음</div>`;
  return html`<div class="foms-cmp-signcell"><div class="foms-cmp-signcell__title">고객 사인</div>${box}</div>`;
}
