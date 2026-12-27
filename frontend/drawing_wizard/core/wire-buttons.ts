// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 단추와 메뉴 잇기. */
import { applyEditBold, setEditAlign, setEditFontSize } from './edit-toolbar';
import { els } from './els';
import { suppressLogoHideUntil } from './form';
import { findObj } from './history';
import { hideLogoPopup, setLogo } from './logo';
import { closeMenus } from './menus';
import { savePreferredTextSize } from './rules';
import { wiz } from './state';
import { editCtx, updateSelectedText } from './text-edit';

// 미니 툴바 — 텍스트 (편집 중이면 선택범위/전체에 실시간 적용, 아니면 선택 객체 통일)
// 편집 중 미니바 버튼 클릭이 오버레이 포커스/선택을 뺏지 않도록 mousedown 기본동작 차단
// (크기 select 는 드롭다운을 열어야 하므로 예외 — blur relatedTarget 로 커밋만 억제).
function keepEditFocus(e) {
  if (!editCtx) { return; }
  if (e.target === els.mtSize || els.mtSize.contains(e.target)) { return; }
  e.preventDefault();
}

function onTextSize() {
  const size = parseInt(els.mtSize.value, 10);
  savePreferredTextSize(size);
  if (editCtx) { setEditFontSize(size); } else { updateSelectedText({ size: size }); }
}

function onBold() {
  if (editCtx) { applyEditBold(); return; }
  const o = findObj(wiz.selected); if (o && o.type === 'text') { updateSelectedText({ bold: !o.bold }); }
}

function onAlignText() {
  if (editCtx) { setEditAlign(editCtx.align === 'center' ? 'left' : 'center'); return; }
  const o = findObj(wiz.selected); if (o && o.type === 'text') { updateSelectedText({ align: o.align === 'center' ? 'left' : 'center' }); }
}

// 로고 팝업
function onLogoPick(e) {
  const b = e.target.closest ? e.target.closest('[data-logo]') : null;
  if (!b) { return; }
  e.stopPropagation(); setLogo(b.getAttribute('data-logo')); hideLogoPopup();
}

// 문서 레벨: 메뉴/팝업 바깥 클릭 닫기
function closeOnOutsideClick(e) {
  if (!e.target.closest('.dws-dropdown')) { closeMenus(); }
  if (Date.now() < suppressLogoHideUntil) {
    /* 로고 셀 열림 제스처의 같은 native click만 무시(이후 바깥 클릭은 정상 닫힘) */
  } else if (!e.target.closest('#dws-logo-popup') && !e.target.closest('#dws-logo-cell')) {
    hideLogoPopup();
  }
}
