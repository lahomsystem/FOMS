/**
 * AS 도면 카드를 시작한다.
 *
 * 새 화면을 본 탭에 옛 화면이 다시 들어오면 옛 카드 스크립트는 쉬고 옛 파일 올리기 스크립트만 돈다.
 * 그 스크립트가 카드를 다루는 이름을 찾으므로 옛 이름으로도 내놓는다.
 */
import { offer } from '../../shell/hub';
import { startAsCard } from './as';
import { base, card, lock, reloadSoon, setStatus } from './as-card';
import { startOnce } from './start-once';

startOnce('__FOMS_DRAWING_AS_BOUND', () => {
  offer('FomsDrawingAsCard', { card, base, lock, setStatus, reloadSoon }, { forOldScripts: true });
  startAsCard();
});
