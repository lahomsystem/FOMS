// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 발주사 로고 고르기. */
import { markDirty } from './backup';
import { ORDER_ID } from './config';
import { els } from './els';
import { currentSheet, recordUndo } from './history';
import { canSave, defaults, logoOptions } from './load';
import { clamp } from './rules';

/** PARTNER-03: 외부 협력사 주문인가 — 서버 기본값이 'partner'(협력사 로고)·'none'(빈칸)일 때. */
export function isPartnerLogoOrder() {
  const d = (defaults && defaults.logo) || '';
  return d === 'partner' || d === 'none';
}

export function renderLogo(logo) {
  // 협력사 주문: 협력사 로고(같은 출처 — PNG 내보내기 캔버스에 들어가야 한다) 또는 빈칸.
  if (isPartnerLogoOrder()) {
    const partner = (defaults.logo === 'partner');
    els.logoImg.hidden = !partner;
    if (partner) {
      els.logoImg.onerror = function () { els.logoImg.hidden = true; };
      els.logoImg.src = '/api/partner/orders/' + ORDER_ID + '/logo';
    }
    return;
  }
  if (isOrdererLogo(logo)) { renderOrdererLogo(logo); return; }
  // 라홈·옛 값 'benissimo'(이미 저장된 시트)만 그 로고, 그 외('haud'/'none'/빈값/기타)는 하우드 로고
  // (하위호환: 기존 저장 'none'도 하우드로 렌더).
  let src = '/static/images/haud-logo.png';
  if (logo === 'lahom') { src = '/static/images/lahom-logo.png'; }
  else if (logo === 'benissimo') { src = '/static/images/benissimo-logo.png'; }
  els.logoImg.onerror = null;
  els.logoImg.src = src;
  els.logoImg.hidden = false;
}

export function isOrdererLogo(v) { return typeof v === 'string' && v.indexOf('orderer:') === 0; }

/** 등록 발주사 로고 — 앱을 거친 같은 출처 그림(PNG 내보내기에 들어간다). 못 읽으면(지운 로고 등) 숨긴다. */
function renderOrdererLogo(key) {
  const opt = logoOptions.filter(function (o) { return o.key === key; })[0];
  els.logoImg.onerror = function () { els.logoImg.hidden = true; };
  els.logoImg.src = opt ? opt.src : '/api/erp/orderer-logos/' + encodeURIComponent(key.slice(8)) + '/image';
  els.logoImg.hidden = false;
}

/** 로고 팝업의 등록 발주사 버튼들(하우드 · 라홈 뒤). */
export function renderLogoPopupOrderers() {
  const box = document.getElementById('dws-logo-popup-orderers');
  if (!box) { return; }
  box.textContent = '';
  logoOptions.forEach(function (o) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'dws-popup-item';
    b.setAttribute('data-logo', o.key);
    b.textContent = o.name;
    box.appendChild(b);
  });
}

export function openLogoPopup() {
  if (!canSave || isPartnerLogoOrder()) { return; }  // 협력사 주문은 라홈·하우드를 고를 수 없다
  const rect = els.logoCell.getBoundingClientRect();
  els.logoPopup.hidden = false;
  els.logoPopup.style.left = clamp(rect.left, 8, window.innerWidth - 140) + 'px';
  els.logoPopup.style.top = clamp(rect.top, 8, window.innerHeight - 140) + 'px';
}

export function hideLogoPopup() { if (els.logoPopup) { els.logoPopup.hidden = true; } }

export function setLogo(v) {
  if (!canSave || !currentSheet()) { return; }
  recordUndo();
  currentSheet().form.logo = v;
  renderLogo(v);
  markDirty();
}
