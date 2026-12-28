/**
 * 작업실 PC 첫 화면의 날짜 판. 문서마다 한 번만 돌고, 화면을 갈아 끼우면 새로 온 판을 켠다.
 *
 * 옛 스크립트가 남은 탭에서는 그것이 새 판도 켜므로 여기서는 쉰다. 그래서 켠 표시를 옛 이름 그대로 남긴다.
 */
import { offer } from '../../shell/hub';
import { fitAll, init as initBoard } from './board-actions';
import { init as initSearch } from './board-as-search';

function start(name: string, init: () => void): boolean {
  if (name in window) return false;
  offer(name, { init }, { forOldScripts: true });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
  document.addEventListener('foms:erp-shell-fragment-swapped', init);
  return true;
}

if (start('FomsB4Actions', initBoard)) window.addEventListener('resize', fitAll);
start('FomsB4AsSearch', initSearch);
