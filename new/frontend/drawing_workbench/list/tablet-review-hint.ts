/** 카드를 길게 누르면 여러 장을 고를 수 있다고 알리는 띠. 닫으면 이 기기에서는 다시 보이지 않는다. */
import { html, setHtml } from '../../shell/html';
import { CARD } from './tablet-gallery-pick';
import { gallery } from './tablet-gallery-screen';

const SEEN_KEY = 'fomsDrawingLongpressHintSeen';

/** 저장소가 막혀 있으면 닫아도 매번 다시 뜨므로 본 것으로 친다. */
function isSeen(): boolean {
  try {
    return Boolean(window.localStorage.getItem(SEEN_KEY));
  } catch {
    return true;
  }
}

function rememberSeen(): void {
  try {
    window.localStorage.setItem(SEEN_KEY, '1');
  } catch (error) {
    console.warn('[foms-drawing-review] 힌트 확인 저장 실패 — 다음에 다시 표시됨', error);
  }
}

export function showHint(): void {
  const cards = gallery();
  if (!cards?.querySelector(CARD) || isSeen()) return;
  const hint = document.createElement('div');
  hint.className = 'foms-drawing-gallery-hint';
  setHtml(hint, html`
    <span>카드를 길게 누르면 여러 건을 선택할 수 있습니다</span>
    <button type="button" class="foms-drawing-gallery-hint__close" aria-label="안내 닫기">×</button>`);
  hint.querySelector('button')!.addEventListener('click', () => {
    hint.remove();
    rememberSeen();
  });
  cards.before(hint);
}
