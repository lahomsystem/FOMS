/** 발주사 로고 고르기. */
import { markDirty } from './backup';
import { ORDER_ID } from './config';
import { els } from './els';
import { currentSheet, recordUndo } from './history';
import { canSave, defaults, logoOptions } from './load';
import type { RawForm } from './raw-types';
import { clamp } from './rules';
import type { LogoOption } from './types';

/** 등록한 발주사의 로고를 가리키는 값. */
type OrdererLogo = `orderer:${string}`;

/** 바깥 협력사의 주문인지. 서버가 로고의 처음 값으로 'partner'(협력사 로고)나 'none'(빈칸)을 준다. */
export function isPartnerLogoOrder(): boolean {
  const d = givenLogo();
  return d === 'partner' || d === 'none';
}

function givenLogo(): string {
  const given: RawForm | null = defaults;
  return (given && given.logo) || '';
}

/** 양식의 로고 칸에 그림을 넣는다. PNG 로 내보낼 때도 들어가게 모두 우리 서버의 주소를 쓴다. */
export function renderLogo(logo: string | null | undefined): void {
  if (isPartnerLogoOrder()) {
    const partner = (givenLogo() === 'partner');
    els.logoImg.hidden = !partner;
    if (partner) {
      els.logoImg.onerror = function () { els.logoImg.hidden = true; };
      els.logoImg.src = '/api/partner/orders/' + ORDER_ID + '/logo';
    }
    return;
  }
  if (isOrdererLogo(logo)) { renderOrdererLogo(logo); return; }
  // 예전에 저장한 시트에는 'benissimo' 나 'none' 도 있다. 이름이 정해진 둘 말고는 모두 기본 로고를 보인다.
  let src = '/static/images/haud-logo.png';
  if (logo === 'lahom') { src = '/static/images/lahom-logo.png'; } // noqa: FOMS1 — 시트에 저장된 로고 값과 그 그림 파일의 이름
  else if (logo === 'benissimo') { src = '/static/images/benissimo-logo.png'; }
  els.logoImg.onerror = null;
  els.logoImg.src = src;
  els.logoImg.hidden = false;
}

export function isOrdererLogo(v: unknown): v is OrdererLogo { return typeof v === 'string' && v.indexOf('orderer:') === 0; }

/** 등록한 발주사의 로고. 지운 로고처럼 불러오지 못하면 숨긴다. */
function renderOrdererLogo(key: OrdererLogo): void {
  const options: LogoOption[] = logoOptions;
  const opt = options.filter(function (o) { return o.key === key; })[0];
  els.logoImg.onerror = function () { els.logoImg.hidden = true; };
  els.logoImg.src = opt ? opt.src : '/api/erp/orderer-logos/' + encodeURIComponent(key.slice(8)) + '/image';
  els.logoImg.hidden = false;
}

/** 로고 창의 처음 단추들 뒤에 등록한 발주사의 단추를 붙인다. */
export function renderLogoPopupOrderers(): void {
  const box = document.getElementById('dws-logo-popup-orderers');
  if (!box) { return; }
  box.textContent = '';
  const options: LogoOption[] = logoOptions;
  options.forEach(function (o) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'dws-popup-item';
    b.setAttribute('data-logo', o.key);
    b.textContent = o.name;
    box.appendChild(b);
  });
}

export function openLogoPopup(): void {
  if (!canSave || isPartnerLogoOrder()) { return; }  // 협력사 주문은 로고를 고를 수 없다
  const rect = els.logoCell.getBoundingClientRect();
  els.logoPopup.hidden = false;
  els.logoPopup.style.left = clamp(rect.left, 8, window.innerWidth - 140) + 'px';
  els.logoPopup.style.top = clamp(rect.top, 8, window.innerHeight - 140) + 'px';
}

export function hideLogoPopup(): void { if (els.logoPopup) { els.logoPopup.hidden = true; } }

export function setLogo(v: string): void {
  const cs = currentSheet();
  if (!canSave || !cs) { return; }
  recordUndo();
  cs.form.logo = v;
  renderLogo(v);
  markDirty();
}
