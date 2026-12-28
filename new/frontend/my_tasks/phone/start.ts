/** 휴대폰: 떠 있는 단추와 그 단추로 여는 창. */
import { closeCover, isCovered } from '../lib/overlays';
import { watchPlace } from '../lib/place';
import { addButton } from './button';
import { arriveAtBase, isGoingBack, leaveView, pushView, savedView, saveView } from './history';
import { Sheet } from './sheet';

export function startPhone(root: HTMLElement): void {
  let isHere = false;

  const leave = () => {
    sheet.close();
    button.allow(isHere);
    button.element.focus({ preventScroll: true });
  };
  const sheet = new Sheet(root, () => {
    leaveView();
    leave();
  }, () => saveView(sheet.view));
  const button = addButton(root, () => {
    // 닫으면서 부른 뒤로 가기가 아직 안 끝났을 때 열면, 그 뒤로 가기가 새로 연 창을 닫는다.
    if (sheet.isOpen || isGoingBack()) return;
    sheet.open({ tab: 'todo', row: '', top: 0 });
    pushView(sheet.view);
    button.allow(false);
  });

  /** 창을 열어 둔 기록으로 돌아왔으면 보던 데서 다시 연다. */
  const reopen = () => {
    const view = savedView();
    if (!view || !isHere || sheet.isOpen) return;
    sheet.open(view);
    button.allow(false);
  };

  window.addEventListener('popstate', () => {
    if (isGoingBack()) arriveAtBase();
    else if (savedView()) reopen();
    else if (sheet.isOpen && isCovered()) {
      closeCover();
      pushView(sheet.view);
    } else if (sheet.isOpen) {
      leave();
      arriveAtBase();
    }
  });

  watchPlace((place) => {
    isHere = place === 'phone';
    if (!isHere && sheet.isOpen) {
      leaveView();
      leave();
    }
    button.allow(isHere && !sheet.isOpen);
    // 목록을 받는 쪽이 준비된 뒤에 연다.
    queueMicrotask(reopen);
  });
}
