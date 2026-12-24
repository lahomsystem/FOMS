/** PC 가운데 칸: 고른 집 하나의 사진 · 사인 · 메모. */
import { asOpenBadge } from '../day-rows';
import { remakeChip } from '../remake';
import { dayWithWeekday } from './dates';
import { detailTop, factRows, memoBox, settlementButton } from './detail';
import { html, type Html } from './html';
import { asText, builtBefore, isAsDone, photosOf } from './orders';
import { AS_OPEN_CHIP, emptyNote, photoButton, thumbInner } from './parts';
import { state } from './state';
import type { Order, Photo, PhotoKind } from './types';

export function orderDetail(order: Order, kind: PhotoKind): Html {
  const isAs = kind === 'as';
  // 시공을 끝낸 뒤 AS 가 접수된 집은 시공 사진도 함께 보인다.
  const buildPhotos = isAs && builtBefore(order) ? photosOf(order, 'construction') : [];
  return html`
    ${detailTop(statusChip(order, isAs), order.customer_name, `#${order.id}`, order.id)}
    <dl class="foms-cmp-facts">${facts(order, isAs)}</dl>
    ${photoBlock(order, kind, photosOf(order, kind))}
    ${buildPhotos.length ? photoBlock(order, 'construction', buildPhotos) : ''}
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

function facts(order: Order, isAs: boolean): Html[] {
  const workers = (isAs && order.as_workers) || order.workers || [];
  const day = isAs ? order.as_visit_date : order.construction_iso;
  return factRows([
    [isAs ? 'AS 방문일' : '시공일', day ? dayWithWeekday(day) : '미정'],
    [isAs ? 'AS 기사' : '시공 기사', workers.join(' · ') || '미정'],
    ['영업 담당', order.manager_name || '-'],
    ['품목', order.items_label || order.product_summary || '-'],
  ]);
}

function photoBlock(order: Order, kind: PhotoKind, photos: readonly Photo[]): Html {
  const thumbs = photos.map((photo, index) => photoButton({
    orderId: order.id, kind, index, label: `사진 ${index + 1} 크게 보기`, inner: thumbInner(photo),
  }));
  return html`<div class="foms-cmp-photos">
    <div class="foms-cmp-photos__label">${kind === 'as' ? 'AS 사진' : '시공 사진'} ${photos.length}장 <span>· 누르면 화면 가득 크게</span></div>
    ${thumbs.length ? html`<div class="foms-cmp-thumbs">${thumbs}</div>` : emptyNote('올라온 사진이 없습니다')}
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
