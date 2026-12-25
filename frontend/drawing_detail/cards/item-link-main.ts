/**
 * 전달 창의 제품 묻기를 시작하고, 전달 창 스크립트가 부르는 이름을 내놓는다. 문서마다 한 번만 돈다.
 *
 * 옛 스크립트가 남은 탭에서는 그것이 새 화면의 창도 맡으므로 여기서는 쉰다.
 */
import { offer } from '../../shell/hub';
import { active, check, links, render, startItemLink } from './item-link';

if (!('FomsItemLink' in window)) {
  startItemLink();
  offer('FomsItemLink', { active, render, check, links }, { forOldScripts: true });
}
