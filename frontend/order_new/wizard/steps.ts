/** 단계를 넘기고 첫 칸에 커서를 둔다. */
import { expandWizardCard, findFirstEmptyProductCard } from './product-cards';
import { renderSummary } from './summary';

export const MAX_STEP = 4;

// 자동 포커스에서 뺄 input type — 값 입력 칸이 아니거나 화면에 없는 것들.
// 날짜·시간 계열도 뺀다: 자동 포커스가 곧바로 네이티브 피커를 열어 화면 절반을 덮는 단말이 있다
// (3단계 첫 칸이 실측일 type=date 다). 날짜는 사용자가 직접 탭해서 고르게 둔다.
const FOCUS_SKIP_TYPES = [
  "hidden", "submit", "button", "reset", "image", "file", "checkbox", "radio",
  "date", "time", "datetime-local", "month", "week",
];

// "사용자가 지금 타이핑할 수 있는 칸" 판정. 숨김·비활성·탭 제외(tabindex=-1)·
// visually-hidden(크기 0) 을 모두 걸러 낸다.
function isFocusableField(el) {
  if (!el || !/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) return false;
  if (el.disabled || el.readOnly) return false;
  if (el.hidden || el.closest("[hidden]")) return false;
  if (el.getAttribute("tabindex") === "-1") return false;
  if (el.tagName === "INPUT" && FOCUS_SKIP_TYPES.indexOf(String(el.type || "text").toLowerCase()) !== -1) {
    return false;
  }
  if (!el.offsetParent) return false; // display:none 인 비활성 단계·접힌 카드
  const rect = el.getBoundingClientRect();
  return rect.width >= 2 && rect.height >= 2;
}

// 해당 단계 패널 안에서 "보이는 첫 입력 칸"을 찾는다. 칸을 하드코딩하지 않으므로
// 3단계(실측일)·4단계(요약 — 입력칸 없음 → null)에도 그대로 적용된다.
function findFirstFocusableField(root, step) {
  const panel = root.querySelector('[data-wizard-step="' + step + '"]');
  if (!panel) return null;
  function scan() {
    let found = null;
    panel.querySelectorAll("input, select, textarea").forEach(function (el) {
      if (!found && isFocusableField(el)) found = el;
    });
    return found;
  }
  let hit = scan();
  if (!hit) {
    // 2단계에서 제품 카드가 모두 접혀 있으면 보이는 칸이 하나도 없다. 첫 빈 카드를 펼치고 다시 찾는다.
    // 카드는 **이 패널 안** 것만 편다 — findFirstEmptyProductCard 는 마법사 전체를 뒤지므로,
    // 4단계(요약)처럼 입력칸이 없는 단계에서 2단계 카드를 몰래 펼치는 일이 생긴다.
    const scanned = findFirstEmptyProductCard(root);
    const card = scanned.firstEmpty || panel.querySelector("[data-product-index]");
    if (card && panel.contains(card)) {
      expandWizardCard(card);
      hit = scan();
    }
  }
  return hit;
}

/**
 * 해당 단계의 첫 입력 칸에 커서를 둔다.
 *
 * iOS 사파리는 사용자 제스처(버튼 탭)가 살아 있는 동안 "동기로" 부른 focus() 에서만
 * 소프트 키보드를 올린다. 그래서 setTimeout/await/smooth 뒤로 절대 미루지 않는다 —
 * 미루면 캐럿만 옮겨지고 키보드가 안 뜬다. 또 setStep 으로 패널이 보이게 된 "뒤"에
 * 불러야 한다(display:none 인 칸은 focus 가 조용히 무시된다).
 * setStep 안에 넣지 않는 이유: 초안 복구·충돌 병합처럼 제스처가 아닌 비동기 경로에서도
 * setStep 이 불리는데, 거기서 포커스를 뺏으면 입력 중인 칸이 튄다.
 */
export function focusStepFirstField(root, step) {
  // 충돌 대화상자가 떠 있으면 뒤쪽 칸으로 포커스가 새면 안 된다(접근성).
  const dialog = root.querySelector("#foms-wizard-conflict");
  if (dialog && dialog.classList.contains("is-open")) return false;
  // 사용자가 이미 마법사 안 어떤 칸에 커서를 두고 있으면 덮어쓰지 않는다
  // (초안 복구 후 돌아온 경우·자동 포커스보다 사용자의 선택이 우선).
  const active = document.activeElement;
  if (active && root.contains(active) && isFocusableField(active)) return true;
  const el = findFirstFocusableField(root, step);
  if (!el) return false;
  try {
    el.focus({ preventScroll: true }); // 화면이 튀지 않게 브라우저 기본 스크롤을 막는다
  } catch (e) {
    el.focus();
  }
  try {
    const v = String(el.value == null ? "" : el.value);
    el.setSelectionRange(v.length, v.length); // 기존 값이 있으면 캐럿을 끝으로
  } catch (e2) {
    /* type=date/select 등은 선택 영역이 없다 */
  }
  // 이미 보이는 칸이면 스크롤하지 않는다. 화면 밖일 때만 즉시(애니메이션 없이) 끌어온다.
  try {
    const r = el.getBoundingClientRect();
    const h = window.innerHeight || document.documentElement.clientHeight;
    if (r.top < 0 || r.bottom > h) el.scrollIntoView({ block: "center" });
  } catch (e3) {
    /* 구형 브라우저 무시 */
  }
  // 실제로 먹었는지 돌려준다. iOS 사파리는 제스처 없는 로드 시점의 focus() 를
  // 받아 주지 않아 여기서 false 가 된다 — 호출부가 그때만 대비책을 건다.
  return document.activeElement === el;
}

/**
 * iOS(아이폰·아이패드) 사파리 계열 여부.
 * iPadOS 13+ 는 UA 가 Mac 으로 위장하므로 maxTouchPoints 로 보강한다
 * (같은 판별이 static/js/orders/estimate-preview.js·mobile-push.js 에도 있다).
 * @returns {boolean}
 */
export function isIosLike() {
  const ua = navigator.userAgent || "";
  if (/iPad|iPhone|iPod/.test(ua)) return true;
  return navigator.platform === "MacIntel"
    && typeof navigator.maxTouchPoints === "number"
    && navigator.maxTouchPoints > 1;
}

export function setStep(root, step) {
  const panels = root.querySelectorAll("[data-wizard-step]");
  panels.forEach(function (panel) {
    const n = parseInt(panel.getAttribute("data-wizard-step"), 10);
    panel.classList.toggle("is-active", n === step);
  });
  const counter = root.querySelector("#foms-wizard-counter");
  if (counter) {
    counter.textContent = step + " / " + MAX_STEP;
  }
  const segs = root.querySelectorAll(".foms-wizard__progress-seg");
  segs.forEach(function (seg, idx) {
    seg.classList.remove("is-done", "is-current");
    if (idx + 1 < step) {
      seg.classList.add("is-done");
    } else if (idx + 1 === step) {
      seg.classList.add("is-current");
    }
  });
  const prev = root.querySelector("#foms-wizard-prev");
  if (prev) {
    prev.disabled = step <= 1;
    prev.style.opacity = step <= 1 ? "0.5" : "1";
  }
  const next = root.querySelector("#foms-wizard-next");
  if (next) {
    // 4단계 등록 버튼은 하나다 — 모든 주문을 등록하며 실측방 PUSH 를 함께 보낸다(2026-10-27 사용자).
    next.textContent = step < MAX_STEP ? "다음 →" : "등록하고 실측 PUSH";
  }
  if (step === MAX_STEP) {
    renderSummary(root);
  }
  root.setAttribute("data-current-step", String(step));
}
