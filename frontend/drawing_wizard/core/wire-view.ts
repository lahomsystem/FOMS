// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 화면을 끌어 옮기고 확대하기. */
import { els } from './els';
import { ZOOM_MAX, ZOOM_MIN, setZoom, zoom } from './menus';
import { isDrawingPen } from './pen-draw';
import { clamp } from './rules';

/* Space+드래그 캔버스 팬(포토샵 hand tool 감각) — els.canvas 스크롤 뷰포트 조작.
   Space 를 홀드한 동안만 드래그가 팬으로 소비된다. capture 단계 mousedown 으로
   Konva 컨테이너(선택/러버밴드/객체드래그)보다 먼저 가로채고, Space 홀드가 아니면
   아무것도 안 하므로 기존 마퀴/객체드래그/텍스트생성(Ctrl/Cmd+클릭)과 무충돌.
   폼 셀/텍스트 편집 중 Space 는 절대 가로채지 않는다(정상 입력). */
function wirePan() {
  let panning = false;
  let spaceHeld = false;
  let startX = 0, startY = 0, startScrollLeft = 0, startScrollTop = 0;
  function isSpaceKey(e) { return e.code === 'Space' || e.key === ' ' || e.key === 'Spacebar'; }
  function onPanMove(e) {
    if (!panning) { return; }
    // 드래그 방향으로 내용이 따라오는 hand tool 감각(범위 밖이면 브라우저가 clamp).
    els.canvas.scrollLeft = startScrollLeft - (e.clientX - startX);
    els.canvas.scrollTop = startScrollTop - (e.clientY - startY);
    e.preventDefault();
  }
  function onPanUp() {
    if (!panning) { return; }
    panning = false;
    window.removeEventListener('mousemove', onPanMove, true);
    window.removeEventListener('mouseup', onPanUp, true);
    els.canvas.classList.remove('dws-panning');
  }
  // capture=true 필수: 버블 단계면 Konva 가 이미 처리해 stopPropagation 이 무효.
  els.canvas.addEventListener('mousedown', function (e) {
    if (!spaceHeld) { return; }           // Space 홀드 없으면 기존 선택/러버밴드/객체드래그 그대로
    e.preventDefault();                   // 텍스트 선택 억제
    e.stopPropagation();                  // Konva 로 전파 차단(선택/러버밴드/객체드래그 미발동)
    panning = true;
    startX = e.clientX; startY = e.clientY;
    startScrollLeft = els.canvas.scrollLeft; startScrollTop = els.canvas.scrollTop;
    els.canvas.classList.add('dws-panning');
    window.addEventListener('mousemove', onPanMove, true);
    window.addEventListener('mouseup', onPanUp, true);
  }, true);

  // Space 홀드 동안 grab 커서(팬 준비). 편집 중이면 폼 입력이 정상 통과하도록 무시.
  window.addEventListener('keydown', function (e) {
    if (!isSpaceKey(e)) { return; }
    const ae = document.activeElement;
    const editing = !!(ae && (ae.isContentEditable || ae.tagName === 'TEXTAREA' || ae.tagName === 'INPUT' || ae.tagName === 'SELECT'));
    if (editing) { return; }              // 폼 셀/텍스트 편집 중 Space 는 정상 입력(가로채지 않음)
    spaceHeld = true;
    e.preventDefault();                   // 페이지 스크롤/포커스 버튼 트리거 방지
    els.canvas.classList.add('dws-pan-ready');
  });
  window.addEventListener('keyup', function (e) {
    if (!isSpaceKey(e)) { return; }
    spaceHeld = false;
    els.canvas.classList.remove('dws-pan-ready');
    onPanUp();                            // 진행 중 팬 종료
  });
  // 창 blur 시 spaceHeld·커서 잔류 방지(Space 뗀 이벤트를 놓친 경우 대비).
  window.addEventListener('blur', function () {
    spaceHeld = false;
    els.canvas.classList.remove('dws-pan-ready');
    onPanUp();
  });
}

/* Alt+휠 = 도면 확대/축소. 일반 휠(Alt 없음)은 기존 스크롤 그대로 관여 안 함.
   커서 아래 논리점을 고정해(포토샵 감각) 줌 전후 scrollLeft/Top 을 보정한다.
   setZoom 이 슬라이더(#dws-zoom-range)·라벨을 자동 갱신하므로 별도 DOM 갱신 불필요.
   __DWS_BOUND 스코프라 1회만 바인딩(idempotent). */
function onWheelZoom(e) {
  // Alt+휠 · Ctrl/Cmd+휠(트랙패드 핀치 포함) = 도면 줌. 브라우저 페이지 줌은 막는다.
  if (!e.altKey && !e.ctrlKey && !e.metaKey) { return; }   // 일반 휠 = 기존 스크롤(관여 안 함)
  e.preventDefault();
  const rect = els.canvas.getBoundingClientRect();
  const px = e.clientX - rect.left, py = e.clientY - rect.top;   // 뷰포트 내 커서 좌표
  const focalLogicalX = (els.canvas.scrollLeft + px) / zoom;     // 커서 아래 논리점(줌 무관)
  const focalLogicalY = (els.canvas.scrollTop + py) / zoom;
  const step = 0.1;                                              // 휠 1노치 = 10%p
  const nz = clamp(zoom + (e.deltaY < 0 ? step : -step), ZOOM_MIN, ZOOM_MAX);
  if (nz === zoom) { return; }            // clamp 경계 도달 → 변화 없음
  setZoom(nz);
  // 커서 아래 논리점이 화면상 같은 위치에 남도록 스크롤 보정(범위 밖은 브라우저 clamp).
  els.canvas.scrollLeft = focalLogicalX * nz - px;
  els.canvas.scrollTop = focalLogicalY * nz - py;
}

/* 손가락 네비게이션(태블릿) — 1지 드래그=팬, 2지=핀치 확대(중점 고정).
   touch-action:none 이라 네이티브 스크롤/줌은 꺼져 있고 여기서 전량 구현한다.
   Apple Pencil(touchType 'stylus')은 그리기(pointer 'pen') 담당이라 제외하고,
   펜슬 필기 중(isDrawingPen)에는 팬/핀치를 억제한다(팜 리젝션). capture+stopPropagation
   으로 Konva 가 손가락 터치를 받지 않게 해 객체 조작·탭을 차단한다. */
function wireTouchNav() {
  if (!els.canvas) { return; }
  let mode = 0;               // 0=없음, 1=팬, 2=핀치
  let startX = 0, startY = 0, startScrollLeft = 0, startScrollTop = 0;
  let startDist = 1, startZoom = 1, focalLogicalX = 0, focalLogicalY = 0;

  function fingerList(touchList) {
    const out = [];
    for (let i = 0; i < touchList.length; i++) {
      if (touchList[i].touchType === 'stylus') { continue; }   // 펜슬 → 그리기 담당(제외)
      out.push(touchList[i]);
    }
    return out;
  }
  function dist(a, b) { const dx = a.clientX - b.clientX, dy = a.clientY - b.clientY; return Math.sqrt(dx * dx + dy * dy); }
  function midpoint(a, b) { return { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 }; }

  function initGesture(fingers) {
    const rect = els.canvas.getBoundingClientRect();
    startScrollLeft = els.canvas.scrollLeft; startScrollTop = els.canvas.scrollTop;
    if (fingers.length >= 2) {
      mode = 2;
      startDist = dist(fingers[0], fingers[1]) || 1;
      startZoom = zoom;
      const m = midpoint(fingers[0], fingers[1]);
      focalLogicalX = (startScrollLeft + (m.x - rect.left)) / zoom;
      focalLogicalY = (startScrollTop + (m.y - rect.top)) / zoom;
    } else {
      mode = 1;
      startX = fingers[0].clientX; startY = fingers[0].clientY;
    }
  }
  function onMove(e) {
    if (mode === 0) { return; }
    const fingers = fingerList(e.touches);
    if (!fingers.length) { return; }
    // 손가락 수 변화(2↔1) → baseline 재설정(급점프 방지).
    if ((mode === 2 && fingers.length < 2) || (mode === 1 && fingers.length >= 2)) { initGesture(fingers); }
    if (e.cancelable) { e.preventDefault(); }
    e.stopPropagation();
    if (mode === 2 && fingers.length >= 2) {
      const rect = els.canvas.getBoundingClientRect();
      const d = dist(fingers[0], fingers[1]) || 1;
      const nz = clamp(startZoom * (d / startDist), ZOOM_MIN, ZOOM_MAX);
      setZoom(nz);
      const m = midpoint(fingers[0], fingers[1]);
      els.canvas.scrollLeft = focalLogicalX * nz - (m.x - rect.left);
      els.canvas.scrollTop = focalLogicalY * nz - (m.y - rect.top);
    } else {
      els.canvas.scrollLeft = startScrollLeft - (fingers[0].clientX - startX);
      els.canvas.scrollTop = startScrollTop - (fingers[0].clientY - startY);
    }
  }
  function onEnd(e) {
    const fingers = fingerList(e.touches);
    if (!fingers.length) {
      mode = 0;
      window.removeEventListener('touchmove', onMove, true);
      window.removeEventListener('touchend', onEnd, true);
      window.removeEventListener('touchcancel', onEnd, true);
    } else {
      initGesture(fingers);   // 남은 손가락으로 재설정(2→1 전환 이어가기)
    }
  }
  els.canvas.addEventListener('touchstart', function (e) {
    if (isDrawingPen) { return; }            // 펜슬 필기 중 → 팜 리젝션(팬/핀치 억제)
    const fingers = fingerList(e.touches);
    if (!fingers.length) { return; }         // 펜슬 단독 터치 → 그리기 담당(관여 안 함)
    e.stopPropagation();                     // Konva 로 손가락 터치 전파 차단(객체 조작·탭 방지)
    if (e.cancelable) { e.preventDefault(); }
    initGesture(fingers);
    window.addEventListener('touchmove', onMove, { capture: true, passive: false });
    window.addEventListener('touchend', onEnd, true);
    window.addEventListener('touchcancel', onEnd, true);
  }, { capture: true, passive: false });
}
