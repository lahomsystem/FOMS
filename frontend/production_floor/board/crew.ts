/** 한 도면을 여럿이 같이 작업하는 칸과 창 글을 내놓는다. 저장은 하지 않는다. */

import { offer } from '../../shell/hub';
import { root } from '../lib/home';
import { board, claim, type Crew, type CrewView, type Mark } from '../lib/links';
import { drawCell } from './crew-cells';
import { planFor } from './crew-plan';
import { crewOf } from './crew-view';

/** 서버에서 받은 사람들을 카드에 적고 돌려준다. */
function setAttrs(card: Element, mark: Mark): CrewView {
  const view = mark.crew ?? {};
  if (view.n) card.setAttribute('data-pp-crew', JSON.stringify(view));
  else card.removeAttribute('data-pp-crew');
  return view;
}

/** 남이 먼저 시작한 도면이면 서버가 준 글을 카드에 말풍선으로 띄운다. */
function notice(card: HTMLElement, text: string): void {
  if (text) claim()?.notice(card, text);
}

export function startCrew(): void {
  if (board()?.root !== root) return;
  offer<Crew>('FomsPartsCrew', { of: crewOf, setAttrs, render: drawCell, plan: planFor, notice });
}
