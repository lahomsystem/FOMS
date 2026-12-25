/** 승인한 뒤 화면을 다시 받아도 보던 카드로 돌아가게 한다. */
import { offer } from '../../shell/hub';

/** 다시 읽기 전에 적어 두는 자리. */
interface Place {
  path: string;
  y: number;
  orderId: string;
  at: number;
}

const RESTORE_KEY = 'foms:quest-approve:restore';
const RESTORE_TTL_MS = 30 * 1000;
const HIGHLIGHT_MS = 2400;

/**
 * 다시 읽은 뒤 돌아올 자리를 적어 둔다(sessionStorage 실패는 무시 — 복원만 못 할 뿐).
 * 같은 경로에서만, 그리고 방금 것만 복원한다(TTL).
 */
export function rememberPlace(orderId: string): void {
  try {
    window.sessionStorage.setItem(
      RESTORE_KEY,
      JSON.stringify({
        path: window.location.pathname + window.location.search,
        y: window.scrollY || window.pageYOffset || 0,
        orderId: String(orderId || ''),
        at: Date.now()
      })
    );
  } catch (e) {
    /* private 모드·저장 차단: 복원 없이 진행 */
  }
}

function takeRememberedPlace(): Place | null {
  let raw = null;
  try {
    raw = window.sessionStorage.getItem(RESTORE_KEY);
    window.sessionStorage.removeItem(RESTORE_KEY);
  } catch (e) {
    return null;
  }
  if (!raw) return null;
  let saved;
  try {
    saved = JSON.parse(raw);
  } catch (e) {
    return null;
  }
  if (!saved || typeof saved !== 'object') return null;
  if (saved.path !== window.location.pathname + window.location.search) return null;
  if (!saved.at || Date.now() - saved.at > RESTORE_TTL_MS) return null;
  return saved;
}

/** 방금 처리한 카드를 잠깐 강조한다(클래스만 — 스타일은 foms-queue-card-v2.css). */
function highlightCard(card: Element) {
  card.classList.add('is-foms-just-approved');
  window.setTimeout(function () {
    card.classList.remove('is-foms-just-approved');
  }, HIGHLIGHT_MS);
}

/**
 * 복원 직전 알림(실측 모바일 통합 목록 전용 — 다른 화면은 듣지 않으므로 동작 불변).
 * 실측 화면은 카드가 숨은 원본 칸에 있어 아래 scrollIntoView 가 먹지 않는다. 그 화면이 이 주문의
 * 담당 탭·묶음을 펼치고 줄로 스크롤한다. 실측 번들은 이 파일보다 늦게 실리므로 같은 값을
 * window.__fomsQuestApproveRestore 에도 남긴다. 듣는 쪽이 처리했으면 preventDefault 로 알린다.
 */
function announceRestore(saved: Place) {
  const detail = { orderId: saved.orderId, path: saved.path, at: Date.now() };
  offer('__fomsQuestApproveRestore', detail, { forOldScripts: true });
  let evt;
  try {
    evt = new CustomEvent('foms:quest-approve:before-restore', { detail: detail, cancelable: true });
  } catch (e) {
    return false;
  }
  return !document.dispatchEvent(evt);
}

export function restorePlace(): void {
  const saved = takeRememberedPlace();
  if (!saved) return;
  if (saved.orderId && announceRestore(saved)) return;
  const card = saved.orderId
    ? document.querySelector('article.queue-card[data-order-id="' + saved.orderId + '"]')
    : null;
  if (card) {
    // 위쪽 내용이 줄거나 늘었을 수 있어 좌표보다 카드 자체가 정확하다.
    card.scrollIntoView({ block: 'center' });
    highlightCard(card);
    return;
  }
  if (typeof saved.y === 'number' && saved.y > 0) {
    window.scrollTo(0, saved.y);
  }
}
