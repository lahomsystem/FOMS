/** 왼쪽 손님 목록을 검색과 묶음 단추로 거른다. */
import { CARD_SELECTOR, CHIP_SELECTOR, FILTER_EMPTY_SELECTOR, LIST_SELECTOR, SEARCH_SELECTOR } from './list';

// ── 검색·필터칩(좌측 큐 표시 카드에만 적용; 우측 패널 재로드 없음) ───────────────
// 한글 초성 자모(음절 → 초성 분해용). 초성 검색 매칭에 사용.
const CHOSUNG = [
  "ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ",
  "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
];

function chosungOf(str) {
  let out = "";
  for (let i = 0; i < str.length; i++) {
    const code = str.charCodeAt(i);
    if (code >= 0xac00 && code <= 0xd7a3) {
      out += CHOSUNG[Math.floor((code - 0xac00) / 588)];
    } else {
      out += str.charAt(i);
    }
  }
  return out;
}

function isChosungQuery(q) {
  if (!q) return false;
  for (let i = 0; i < q.length; i++) {
    if (CHOSUNG.indexOf(q.charAt(i)) === -1) return false;
  }
  return true;
}

function cardMatchesSearch(card, q) {
  if (!q) return true;
  const name = card.getAttribute("data-customer") || "";
  const addr = card.getAttribute("data-address") || "";
  if (name.indexOf(q) !== -1 || addr.indexOf(q) !== -1) return true;
  // 초성 질의(자모만)일 때 고객명 초성 시퀀스로 추가 매칭.
  if (isChosungQuery(q) && chosungOf(name).indexOf(q) !== -1) return true;
  return false;
}

function cardMatchesBucket(card, bucket) {
  if (!bucket || bucket === "all") return true;
  const raw = card.getAttribute("data-measure-days");
  const undated = raw === null || raw === "";
  if (bucket === "undated") return undated;
  if (undated) return false;
  const days = parseInt(raw, 10);
  if (isNaN(days)) return false;
  if (bucket === "today") return days === 0;
  if (bucket === "week") return days >= 0 && days <= 6;
  return true;
}

function setActiveChip(chip) {
  const chips = document.querySelectorAll(CHIP_SELECTOR);
  Array.prototype.forEach.call(chips, function (el) {
    const on = el === chip;
    el.classList.toggle("is-active", on);
    el.setAttribute("aria-pressed", on ? "true" : "false");
  });
}

function applyFilters() {
  const list = document.querySelector(LIST_SELECTOR);
  if (!list) return;
  const searchEl = list.querySelector(SEARCH_SELECTOR);
  const q = searchEl ? searchEl.value.trim().toLowerCase() : "";
  const activeChip = list.querySelector(CHIP_SELECTOR + ".is-active");
  const bucket = activeChip ? activeChip.getAttribute("data-measure-bucket") : "all";
  const cards = list.querySelectorAll(CARD_SELECTOR);
  let visible = 0;
  Array.prototype.forEach.call(cards, function (card) {
    const show = cardMatchesSearch(card, q) && cardMatchesBucket(card, bucket);
    card.classList.toggle("is-filtered-out", !show);
    if (show) visible += 1;
  });
  const emptyEl = list.querySelector(FILTER_EMPTY_SELECTOR);
  if (emptyEl) {
    // 원본 카드가 있으면서 필터 결과 0건일 때만 필터-빈 안내 노출.
    emptyEl.hidden = !(cards.length > 0 && visible === 0);
  }
}
