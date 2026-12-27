/** 제품마다 시공자를 고른다. 누르기와 저장은 이름판이 맡고, 여기서는 상차 단추가 바꾼 품목 참조를 따라 고친다. */
import { listenOnDocument } from '../lib/listen';
import { fixRefs } from './refs';

export function startItemWorkers(root: HTMLElement): void {
  listenOnDocument(root, {
    'foms:ship-refs-changed': ({ detail: { orderId, refs } }) => fixRefs(orderId, refs),
  });
}
