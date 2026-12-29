/** 폰 화면의 카드와 줄: 시공 기사 · 영업 · 관리자가 보는 집 하나씩. */
import { html, NOTHING, type Html } from '../shell/html';
import { workerItems } from './lib/detail';
import { ICON } from './lib/icons';
import { asText, asWorker, firstWorker, isAsDone, isAsOpen, itemsText, photosOf } from './lib/orders';
import { AS_OPEN_CHIP, photoButton, photoCountChip, thumbInner } from './lib/parts';
import { joinDots } from './lib/text';
import type { Order, Photo, PhotoKind } from './lib/types';

/** 카드에 작은 그림을 몇 칸 놓을까. */
const THUMB_SLOTS = 4;

function cardTop(when: string, chips: Html | Html[], id: number): Html {
  return html`<div class="foms-cmp-card__top">
    <span class="foms-cmp-card__when">${when}</span>${chips}<span class="foms-cmp-card__no">#${id}</span>
  </div>`;
}

function cardName(order: Order): Html {
  return html`<strong class="foms-cmp-card__name">${order.customer_name}</strong>`;
}

function addressLine({ address }: Order): Html {
  return address ? html`<div class="foms-cmp-card__sub">${address}</div>` : NOTHING;
}

/** 공동 시공이면 기사마다 맡은 제품을, 아니면 짧은 글을 적는다. */
function crewLine({ worker_items: rows }: Order, text: string): Html {
  return html`<div class="foms-cmp-card__crew">${ICON.crew}${rows?.length ? html`<div>${workerItems(rows)}</div>` : text}</div>`;
}

/** 시공 사진 네 칸. 다섯 장부터는 넷째 칸에 남은 장수를 적는다. */
function constructionThumbs(order: Order): Html {
  const photos = photosOf(order, 'construction');
  if (!photos.length) return NOTHING;
  const label = '사진 크게 보기';
  const slots = photos.slice(0, THUMB_SLOTS).map((photo, index) => {
    if (index < THUMB_SLOTS - 1 || photos.length <= THUMB_SLOTS) {
      return photoButton({ orderId: order.id, kind: 'construction', index, label, inner: thumbInner(photo) });
    }
    return html`<button type="button" class="foms-cmp-thumb is-more" data-cmp-view="${order.id}"
      data-kind="construction" data-index="${index}" aria-label="${label}">+${photos.length - index}</button>`;
  });
  return html`<div class="foms-cmp-thumbs">${slots}</div>`;
}

function postedText(order: Order): string {
  const time = (order.completed_at || '').slice(11, 16);
  const start = `오늘 ${time && `${time} `}`;
  return isAsDone(order) ? joinDots([`${start}AS 완료`, asText(order)]) : `${start}완료`;
}

function todayActions(order: Order, canUpload: boolean): Html {
  const count = order.photo_count || 0;
  return html`<div class="foms-cmp-actions">
    <button type="button" class="foms-cmp-btn" data-cmp-view="${order.id}" data-kind="construction"
      data-index="0"${count ? '' : ' disabled'}>${ICON.photo}${count ? `사진 ${count}장 보기` : '사진 없음'}</button>
    ${canUpload ? html`<button type="button" class="foms-cmp-btn" data-cmp-upload="${order.id}">${ICON.camera}사진 더 올리기</button>` : ''}
  </div>`;
}

/** 시공 기사: 오늘 끝낸 집. */
export function todayCard(order: Order, canUpload: boolean): Html {
  const chips = [html`<span class="foms-cmp-chip has-icon">${ICON.check}완료</span>`];
  if (isAsDone(order)) chips.push(html`<span class="foms-cmp-chip is-alert">AS</span>`);
  return html`<article class="foms-cmp-card" data-order-id="${order.id}">
    ${cardTop('오늘', chips, order.id)}
    ${cardName(order)}
    ${addressLine(order)}
    ${order.worker_count ? crewLine(order, `${order.worker_count}명 · ${firstWorker(order)}`) : ''}
    ${constructionThumbs(order)}
    ${todayActions(order, canUpload)}
    <div class="foms-cmp-card__posted">${postedText(order)}</div>
  </article>`;
}

function isByInstaller(photo: Photo): boolean {
  return photo.uploader_side === 'installer';
}

/** 올린 사람마다 나눈 AS 사진. 단추에는 묶음 안이 아니라 AS 사진 전체에서의 차례를 적는다. */
function asPhotoGroup(order: Order, title: string, belongs: (photo: Photo) => boolean): Html {
  const items = photosOf(order, 'as').map((photo, index) => ({ photo, index })).filter(({ photo }) => belongs(photo));
  if (!items.length) return NOTHING;
  return html`<div class="foms-cmp-asgroup">
    <div class="foms-cmp-asgroup__title">${title} ${items.length}장</div>
    <div class="foms-cmp-thumbs is-small">${items.slice(0, THUMB_SLOTS).map(({ photo, index }) => photoButton({
      orderId: order.id, kind: 'as', index, label: `${title} 크게 보기`, inner: thumbInner(photo),
    }))}</div>
  </div>`;
}

function disabledButton(icon: Html, label: string): Html {
  return html`<button type="button" class="foms-cmp-btn" disabled>${icon}${label}</button>`;
}

function phoneButton({ phone }: Order): Html {
  if (!phone) return disabledButton(ICON.phone, '전화');
  return html`<a class="foms-cmp-btn" href="tel:${phone.replace(/[^0-9+]/g, '')}">${ICON.phone}전화</a>`;
}

function mapButton({ address }: Order): Html {
  if (!address) return disabledButton(ICON.route, '길찾기');
  return html`<a class="foms-cmp-btn" href="https://map.kakao.com/link/search/${encodeURIComponent(address)}"
    target="_blank" rel="noopener">${ICON.route}길찾기</a>`;
}

function asWhen(order: Order): string {
  return order.as_visit_label || '날짜 미정';
}

/** 시공 기사: 가야 할 AS. */
export function asVisitCard(order: Order): Html {
  const chip = html`<span class="foms-cmp-chip is-alert has-icon">${ICON.wrench}AS 접수</span>`;
  return html`<article class="foms-cmp-card is-as" data-order-id="${order.id}">
    ${cardTop(asWhen(order), chip, order.id)}
    ${cardName(order)}
    ${addressLine(order)}
    <div class="foms-cmp-fix">
      <div class="foms-cmp-fix__title">고칠 것</div>
      <div class="foms-cmp-fix__body">${asText(order) || '적힌 내용이 없습니다'}</div>
    </div>
    ${asPhotoGroup(order, '시공자가 올린 사진', isByInstaller)}
    ${asPhotoGroup(order, 'AS 담당이 올린 AS 도면', (photo) => !isByInstaller(photo))}
    <div class="foms-cmp-actions">${phoneButton(order)}${mapButton(order)}</div>
  </article>`;
}

/** 영업: 이번 주에 시공이 끝난 고객. */
export function salesWeekCard(order: Order): Html {
  const worker = firstWorker(order);
  return html`<article class="foms-cmp-card" data-order-id="${order.id}">
    ${cardTop(order.construction_label || '-', html`<span class="foms-cmp-chip">완료</span>`, order.id)}
    ${cardName(order)}
    <div class="foms-cmp-card__sub">${itemsText(order)}</div>
    ${worker ? crewLine(order, `시공 기사 ${worker}`) : ''}
    ${constructionThumbs(order)}
    <button type="button" class="foms-cmp-btn is-as" data-cmp-as="${order.id}">${ICON.wrench}AS 접수</button>
  </article>`;
}

/** 영업: 진행 중인 AS. */
export function salesAsCard(order: Order): Html {
  const worker = asWorker(order);
  return html`<article class="foms-cmp-card is-as is-tight" data-order-id="${order.id}" data-cmp-view="${order.id}"
    data-kind="as" data-index="0">
    ${cardTop(asWhen(order), AS_OPEN_CHIP, order.id)}
    ${cardName(order)}
    <div class="foms-cmp-card__sub foms-cmp-card__sub--flat">
      ${joinDots(['방문', worker && `AS 기사 ${worker}`, asText(order)])}
    </div>
  </article>`;
}

/** 재시공 중인 집. 누르면 시공 사진이 열린다. */
export function remakeCard(order: Order, when: string, chip: Html): Html {
  const worker = firstWorker(order);
  const sub = joinDots([order.remake?.items_text, worker && `시공 기사 ${worker}`]);
  return html`<article class="foms-cmp-card is-remake is-tight" data-order-id="${order.id}" data-cmp-view="${order.id}"
    data-kind="construction" data-index="0">
    ${cardTop(when, chip, order.id)}
    ${cardName(order)}
    ${addressLine(order)}
    ${sub ? html`<div class="foms-cmp-card__sub foms-cmp-card__sub--flat">${sub}</div>` : ''}
  </article>`;
}

function rowHtml(order: Order, kind: PhotoKind, name: Html, sub: string, chips: Html | Html[]): Html {
  return html`<button type="button" class="foms-cmp-row" data-cmp-view="${order.id}" data-kind="${kind}" data-index="0">
    <span class="foms-cmp-row__main">
      <span class="foms-cmp-row__name">${name}</span>
      <span class="foms-cmp-row__sub">${sub}</span>
    </span>
    ${chips}
    ${ICON.arrow}
  </button>`;
}

/** 끝난 집 한 줄. */
export function doneRow(order: Order): Html {
  return rowHtml(order, 'construction', html`${order.customer_name}`, itemsText(order), photoCountChip(order.photo_count));
}

/** 주문 번호까지 적는 한 줄. */
export function numberedRow(order: Order, sub: string, chips: Html | Html[], kind: PhotoKind = 'construction'): Html {
  return rowHtml(order, kind, html`${order.customer_name}<small>#${order.id}</small>`, sub, chips);
}

export function asOpenBadge(order: Order): Html {
  return isAsOpen(order) ? AS_OPEN_CHIP : NOTHING;
}

/** 사진 장수와, AS 가 접수된 집이면 'AS 접수' 배지. */
export function constructionChips(order: Order): Html[] {
  return [photoCountChip(order.photo_count), asOpenBadge(order)];
}

/** 시공을 끝낸 뒤 AS 가 걸린 집을 본 시공일에도 보여 주는 줄. 끝난 집 숫자에는 세지 않는다. */
export function constructionDayRow(order: Order): Html {
  return numberedRow(order, itemsText(order), constructionChips(order));
}
