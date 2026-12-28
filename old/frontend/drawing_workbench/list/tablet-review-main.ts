/**
 * 태블릿 작업실에서 도면 그림을 누르면 크게 띄우고 바로 판정하게 한다. 문서마다 한 번만 돌아, 화면을 갈아 끼워도 한 번만 듣는다.
 *
 * 옛 스크립트가 남은 탭에서는 그것이 새 화면도 맡으므로 여기서는 쉰다. 그래서 켠 표시를 옛 이름 그대로 남긴다.
 */
import { ask, offer } from '../../shell/hub';
import { closestOf } from './tablet-gallery-screen';
import { FILES_NAME, MARKER } from './tablet-review-cards';
import { showHint } from './tablet-review-hint';
import { openCard } from './tablet-review-judge';
import { showStrip } from './tablet-review-viewer';

const BOUND = '__FOMS_DRAWING_REVIEW_BOUND';
/** 카드 고르기와 달리 태블릿 모양 파일이 실렸는지는 보지 않는다. */
const LANDSCAPE_TOUCH = window.matchMedia('(min-width: 992px) and (orientation: landscape) and (pointer: coarse)');

/** 카드가 링크라서 막지 않으면 상세 화면으로 간다. 태블릿이 아니면 그대로 가게 둔다. */
function onClick(e: Event): void {
  const marker = LANDSCAPE_TOUCH.matches ? closestOf(e, MARKER) : null;
  if (!marker) return;
  e.preventDefault();
  e.stopPropagation();
  if (marker.hasAttribute(FILES_NAME)) openCard(marker);
  else showStrip(marker);
}

if (!ask(BOUND)) {
  offer(BOUND, true, { forOldScripts: true });
  document.addEventListener('click', onClick);
  if (LANDSCAPE_TOUCH.matches) showHint();
}
