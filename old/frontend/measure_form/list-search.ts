/** 왼쪽 손님 목록을 검색과 묶음 단추로 거른다. */
import { listen } from '../shell/listen';
import { CARD_SELECTOR, CHIP_SELECTOR, cohortActive, FILTER_EMPTY_SELECTOR, LIST_SELECTOR, SEARCH_SELECTOR } from './list';

// 초성으로 찾을 때 쓴다.
const CHOSUNG = [
  "ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ",
  "ㅆ", "ㅇ", "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
];

function chosungOf(str: string): string {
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

function isChosungQuery(q: string): boolean {
  if (!q) return false;
  for (let i = 0; i < q.length; i++) {
    if (CHOSUNG.indexOf(q.charAt(i)) === -1) return false;
  }
  return true;
}

function cardMatchesSearch(card: Element, q: string): boolean {
  if (!q) return true;
  const name = card.getAttribute("data-customer") || "";
  const addr = card.getAttribute("data-address") || "";
  if (name.indexOf(q) !== -1 || addr.indexOf(q) !== -1) return true;
  // 초성만 쳤으면 손님 이름의 초성과도 견준다.
  if (isChosungQuery(q) && chosungOf(name).indexOf(q) !== -1) return true;
  return false;
}

function cardMatchesBucket(card: Element, bucket: string | null): boolean {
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

function setActiveChip(chip: Element): void {
  const chips = document.querySelectorAll(CHIP_SELECTOR);
  Array.prototype.forEach.call(chips, function (el: Element) {
    const on = el === chip;
    el.classList.toggle("is-active", on);
    el.setAttribute("aria-pressed", on ? "true" : "false");
  });
}

// 이미 그려 둔 카드를 보이거나 감추기만 한다. 서버에 다시 묻지 않고, 오른쪽에 연 주문도 그대로 둔다.
function applyFilters(): void {
  const list = document.querySelector(LIST_SELECTOR);
  if (!list) return;
  const searchEl = list.querySelector<HTMLInputElement>(SEARCH_SELECTOR);
  const q = searchEl ? searchEl.value.trim().toLowerCase() : "";
  const activeChip = list.querySelector(CHIP_SELECTOR + ".is-active");
  const bucket = activeChip ? activeChip.getAttribute("data-measure-bucket") : "all";
  const cards = list.querySelectorAll(CARD_SELECTOR);
  let visible = 0;
  Array.prototype.forEach.call(cards, function (card: Element) {
    const show = cardMatchesSearch(card, q) && cardMatchesBucket(card, bucket);
    card.classList.toggle("is-filtered-out", !show);
    if (show) visible += 1;
  });
  const emptyEl = list.querySelector<HTMLElement>(FILTER_EMPTY_SELECTOR);
  if (emptyEl) {
    // 손님이 처음부터 없을 때는 다른 안내가 있으므로, 걸러서 0건이 됐을 때만 보인다.
    emptyEl.hidden = !(cards.length > 0 && visible === 0);
  }
}

function onClick(ev: MouseEvent): void {
  if (!cohortActive() || !(ev.target instanceof Element)) return;
  const chip = ev.target.closest(CHIP_SELECTOR);
  if (!chip?.closest(LIST_SELECTOR)) return;
  ev.preventDefault();
  setActiveChip(chip);
  applyFilters();
}

function onInput(ev: Event): void {
  if (!cohortActive() || !(ev.target instanceof Element)) return;
  if (ev.target.matches(SEARCH_SELECTOR) && ev.target.closest(LIST_SELECTOR)) applyFilters();
}

/** 검색 칸과 묶음 단추를 듣는다. */
export function startListSearch(leaving: AbortSignal): void {
  listen(leaving, document, "click", onClick);
  listen(leaving, document, "input", onInput);
}
