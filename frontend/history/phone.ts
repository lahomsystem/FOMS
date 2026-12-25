/** 휴대폰의 과거 이력 화면. 처음 열면 찾는 칸에 커서를 두고, 주소에 적힌 주문의 카드를 눈에 띄게 보인다. */
import { stopWhenRemoved } from "../shell/screen";

/** 셸이 화면이나 옆 창에 새 조각을 넣었다는 신호. */
const SWAPPED = "foms:erp-shell-fragment-swapped";

/** 아직 아무것도 찾지 않았으면 바로 적을 수 있게 한다. */
function focusSearch(): void {
  const shell = document.querySelector(".erp-history-mobile-shell[data-erp-mobile-v2='true']");
  if (!shell) return;
  const input = document.getElementById("erp-history-search-q");
  if (!input) return;
  const empty = shell.querySelector(".erp-history-mobile-empty");
  if (!empty) return;
  if (window.matchMedia("(max-width: 991.98px)").matches) {
    input.focus({ preventScroll: true });
  }
}

/** 주소의 `focus_order` 가 가리키는 카드로 화면을 옮긴다. */
function highlightOrder(): void {
  const root = document.querySelector(`.erp-history-mobile-shell[data-erp-mobile-v2="true"]`);
  if (!root) return;

  const focusOrder = new URLSearchParams(window.location.search).get("focus_order");
  if (!focusOrder) return;

  const focusCard = root.querySelector(`.foms-queue-card-v2[data-order-id="${focusOrder}"]`)
    || root.querySelector(`.erp-history-mobile-card[data-order-id="${focusOrder}"]`);
  if (!focusCard) return;

  focusCard.classList.add("is-focused");
  window.setTimeout(function () {
    focusCard.scrollIntoView({ behavior: "smooth", block: "center" });
  }, 120);
}

function start(): void {
  highlightOrder();
  focusSearch();
}

/**
 * 화면을 열 때 한 번 하고, 화면이 보이는 동안에는 조각이 들어왔다는 신호가 올 때마다 다시 한다. 태블릿에서 옆 창만 열려도 이 신호가 온다.
 *
 * 다른 화면으로 옮기면 신호를 더 듣지 않는다. 새로 들어온 과거 이력 화면은 시작 파일이 다시 돌면서 스스로 한다.
 */
export function startPhone(root: HTMLElement): void {
  const again = (): void => {
    if (root.isConnected) start();
  };
  start();
  document.addEventListener(SWAPPED, again);
  stopWhenRemoved(root, [() => document.removeEventListener(SWAPPED, again)]);
}
