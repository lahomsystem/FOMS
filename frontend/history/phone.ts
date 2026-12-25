/** 휴대폰의 수정 이력 화면. 처음 열면 찾는 칸에 커서를 두고, 주소에 적힌 주문의 카드를 눈에 띄게 보인다. */
import { startScreen } from '../shell/start';

/** 아직 아무것도 찾지 않았으면 바로 적을 수 있게 한다. */
function focusSearch(): void {
  var shell = document.querySelector(".erp-history-mobile-shell[data-erp-mobile-v2='true']");
  if (!shell) return;
  var input = document.getElementById("erp-history-search-q");
  if (!input) return;
  var empty = shell.querySelector(".erp-history-mobile-empty");
  if (!empty) return;
  if (window.matchMedia("(max-width: 991.98px)").matches) {
    input.focus({ preventScroll: true });
  }
}

/** 주소의 `focus_order` 가 가리키는 카드로 화면을 옮긴다. */
function highlightOrder(): void {
  var root = document.querySelector('.erp-history-mobile-shell[data-erp-mobile-v2="true"]');
  if (!root) return;

  var focusOrder = new URLSearchParams(window.location.search).get('focus_order');
  if (!focusOrder) return;

  var focusCard = root.querySelector('.foms-queue-card-v2[data-order-id="' + focusOrder + '"]')
    || root.querySelector('.erp-history-mobile-card[data-order-id="' + focusOrder + '"]');
  if (!focusCard) return;

  focusCard.classList.add('is-focused');
  window.setTimeout(function () {
    focusCard!.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, 120);
}

function start(): void {
  highlightOrder();
  focusSearch();
}

/**
 * 처음 한 번 하고, 그 뒤로는 화면 조각이 들어왔다는 신호가 올 때마다 다시 한다. 태블릿에서 옆 창만 열려도 이 신호가 온다.
 *
 * 신호는 문서에 한 번만 걸어 두면 화면을 갈아 끼워도 남는다. 다시 불렸을 때 바로 하지 않는 까닭은 곧이어 오는 신호에 맡기기 위해서다.
 */
function startAndListen(): void {
  const page = document.documentElement;
  if (page.dataset.historyPhone) return;
  page.dataset.historyPhone = 'listening';
  start();
  document.addEventListener('foms:erp-shell-fragment-swapped', start);
}

startScreen('.erp-history-mobile-shell[data-erp-mobile-v2="true"]', '__HISTORY_FOMS_BOUND', startAndListen);
