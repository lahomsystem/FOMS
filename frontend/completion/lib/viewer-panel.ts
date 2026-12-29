/** 사진 크게 보기 창의 그림: 가운데 사진, 아래 작은 그림 줄, PC 에서만 보이는 오른쪽 칸. */
import { factRows, memoBox, orderFacts, orderPageUrl, workerItems } from './detail';
import { html, NOTHING, type Html } from '../../shell/html';
import { asText, photosOf } from './orders';
import { isVideo } from './parts';
import { groupedStrip, shotOwner } from './photo-groups';
import { state } from './state';
import type { Photo, PhotoKind, ViewerOrder } from './types';

/** 창에서 넘겨 보는 한 장. 고객 사인도 사진 뒤에 한 장으로 붙는다. */
export interface Shot {
  url?: string;
  /** 원본을 기다리는 동안 먼저 띄울 중간 크기. */
  mid: string;
  thumb?: string;
  filename?: string;
  key?: string;
  isVideo: boolean;
  isSign: boolean;
  signedBy: string;
}

export interface ViewerContent {
  order: ViewerOrder;
  kind: PhotoKind;
  shots: Shot[];
  index: number;
}

const CLOSE_PATH = 'M6 6l12 12M18 6L6 18';

function lineIcon(path: string, size: number, color = '#ffffff', width = 2.2): Html {
  return html`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round" aria-hidden="true"><path d="${path}"/></svg>`;
}

/** 원본은 무거워 긴 변 640px 그림을 먼저 띄운다. */
function midUrl(smallUrl: string | undefined): string {
  return smallUrl ? `${smallUrl}${smallUrl.includes('?') ? '&' : '?'}w=640` : '';
}

function photoShot(photo: Photo): Shot {
  return {
    url: photo.view_url,
    mid: midUrl(photo.small_url),
    thumb: photo.small_url || photo.view_url,
    filename: photo.filename,
    key: photo.storage_key,
    isVideo: isVideo(photo),
    isSign: false,
    signedBy: '',
  };
}

function signShot({ view_url, small_url, signed_by_name }: Photo): Shot {
  return {
    url: view_url, mid: '', thumb: small_url || view_url, filename: '고객 사인',
    isVideo: false, isSign: true, signedBy: signed_by_name || '',
  };
}

export function shotsOf(order: ViewerOrder, kind: PhotoKind): Shot[] {
  const shots = photosOf(order, kind).map(photoShot);
  const sign = kind === 'as' ? null : order.signature;
  return sign?.view_url ? [...shots, signShot(sign)] : shots;
}

function dateWord(order: ViewerOrder, kind: PhotoKind): string {
  const [day, word] = kind === 'as'
    ? [order.as_visit_date, 'AS']
    : [order.construction_iso, order.visit_word || '시공'];
  return `${day ? String(day).slice(5, 10) : '날짜 미정'} ${word}`;
}

function placeText({ shots, index }: ViewerContent): string {
  const shot = shots[index];
  if (shot?.isSign) return `고객 사인${shot.signedBy ? ` · ${shot.signedBy}` : ''}`;
  const count = shots.filter(({ isSign }) => !isSign).length;
  return count ? `${index + 1} / ${count}장` : '사진 없음';
}

function bigShot(shot: Shot | undefined): Html {
  if (!shot) return NOTHING;
  if (shot.isVideo) return html`<video src="${shot.url}" controls playsinline preload="metadata"></video>`;
  return html`<img src="${shot.mid || shot.url}" data-full="${shot.url}" alt="${shot.filename}">`;
}

function stepButton(step: -1 | 1): Html {
  const [side, label, path] = step < 0 ? ['is-prev', '앞 사진', 'M15 6l-6 6 6 6'] : ['is-next', '다음 사진', 'M9 6l6 6-6 6'];
  return html`<button type="button" class="foms-cmp-viewer__icon foms-cmp-viewer__nav ${side}"
    data-viewer-step="${step}" aria-label="${label}">${lineIcon(path, 20)}</button>`;
}

function stripItem(shot: Shot, i: number, index: number): Html {
  return html`
    ${shot.isSign ? html`<span class="foms-cmp-viewer__strip-label">사인</span>` : ''}
    <button type="button" class="foms-cmp-viewer__chip${shot.isSign ? ' is-sign' : ''}${i === index ? ' is-active' : ''}"
      data-viewer-go="${i}" aria-label="${shot.isSign ? '고객 사인 보기' : '사진 고르기'}">
      ${shot.isVideo ? html`&#9654;` : html`<img src="${shot.thumb}" alt="" loading="lazy">`}
    </button>`;
}

/** 다녀온 날의 사진 창에서는 올리지 못한다. 올려도 그날 줄에 붙지 않는다. */
function uploadButton(order: ViewerOrder, className: string): Html {
  if (!state.canUpload || order.no_upload) return NOTHING;
  return html`<button type="button" class="${className}" data-viewer-upload>사진 더 올리기</button>`;
}

export function viewerPanel(content: ViewerContent): Html {
  const { order, kind, shots, index } = content;
  const shot = shots[index];
  const hasMany = shots.length > 1;
  const isAs = kind === 'as';
  const chips = shots.map((one, i) => stripItem(one, i, index));
  const memo = isAs ? asText(order) : String(order.completion_note || '').trim();
  const upload = uploadButton(order, 'foms-cmp-viewer__upload');
  return html`
    <header class="foms-cmp-viewer__head">
      <div class="foms-cmp-viewer__titles">
        <strong>${order.customer_name} · #${order.id}</strong>
        <span>${dateWord(order, kind)}<i>${placeText(content)}</i></span>
      </div>
      <button type="button" class="foms-cmp-viewer__icon" data-viewer-close aria-label="닫기">${lineIcon(CLOSE_PATH, 24)}</button>
    </header>
    <div class="foms-cmp-viewer__stage">
      <div class="foms-cmp-viewer__frame${shot?.isSign ? ' is-sign' : ''}">${bigShot(shot)}</div>
      ${hasMany ? [stepButton(-1), stepButton(1)] : ''}
    </div>
    ${isAs ? '' : shotOwner(order, index)}
    ${hasMany ? html`<div class="foms-cmp-viewer__strip">${isAs ? chips : groupedStrip(order, chips)}</div>` : ''}
    <div class="foms-cmp-viewer__memo">
      ${isAs || !order.worker_items?.length ? '' : html`<div class="foms-cmp-viewer__memo-title">시공 기사</div>
        <div class="foms-cmp-viewer__memo-body">${workerItems(order, true)}</div>`}
      <div class="foms-cmp-viewer__memo-title">${isAs ? '고칠 것' : '기사님이 남긴 말'}</div>
      <div class="foms-cmp-viewer__memo-body">${memo || '없음'}</div>
    </div>
    ${upload === NOTHING ? '' : html`<div class="foms-cmp-viewer__actions">${upload}</div>`}
    ${sidePanel(content)}`;
}

function sideFacts(order: ViewerOrder, isAs: boolean): Html[] {
  const { day, workers, sales, items } = orderFacts(order, isAs);
  return factRows([workers, sales, items, day]);
}

function signBox({ signature }: ViewerOrder): Html {
  const image = signature?.view_url
    ? html`<img src="${signature.small_url || signature.view_url}" alt="고객 사인">`
    : html`<span>없음</span>`;
  return html`<div><div class="foms-cmp-vaside__label">고객 사인</div><div class="foms-cmp-vaside__sign">${image}</div></div>`;
}

function downloadButton({ order, kind, shots, index }: ViewerContent): Html {
  const shot = shots[index];
  const photo = shot?.isSign ? order.signature : photosOf(order, kind)[index];
  const url = photo?.download_url || photo?.view_url || shot?.url;
  return url
    ? html`<a class="foms-cmp-vaside__btn" href="${url}" download>원본 내려받기</a>`
    : html`<span class="foms-cmp-vaside__btn is-off">원본 내려받기</span>`;
}

function sidePanel(content: ViewerContent): Html {
  const { order, kind } = content;
  const isAs = kind === 'as';
  return html`<aside class="foms-cmp-vaside">
    <button type="button" class="foms-cmp-vaside__close" data-viewer-close>${lineIcon(CLOSE_PATH, 16, 'currentColor', 2.4)}닫기</button>
    <dl class="foms-cmp-vaside__facts">${sideFacts(order, isAs)}</dl>
    ${isAs ? '' : signBox(order)}
    ${isAs ? memoBox('고칠 것', asText(order), '없음') : memoBox('기사님이 남긴 말', order.completion_note, '없음')}
    ${memoBox('못 끝낸 것', order.remaining_summary, '없음')}
    <div class="foms-cmp-vaside__foot">
      ${uploadButton(order, 'foms-cmp-vaside__upload')}
      <div class="foms-cmp-vaside__pair">
        ${downloadButton(content)}
        <a class="foms-cmp-vaside__btn" href="${orderPageUrl(order.id)}">주문 자세히 열기</a>
      </div>
    </div>
  </aside>`;
}
