/** 카드의 도면을 크게 띄우고, 보면서 고객컨펌을 적거나 돌려보낸 뒤 다음 도면으로 넘어간다. */
import { closestOf } from './tablet-gallery-screen';
import { CARD } from './tablet-gallery-pick';
import { addReason, lockBar, makeBar, makeOrderLine, noteText, notify, showPanel } from './tablet-review-bar';
import { filesOf, markReturned, nextWaiting, thumbOf } from './tablet-review-cards';
import { postJudgment } from './tablet-review-send';
import { closeViewer, showFiles, shownKey } from './tablet-review-viewer';

interface Judgment {
  path: string;
  payload: object;
  /** 서버가 글을 주지 않았을 때 보일 글. */
  done: string;
  /** 받아들여진 뒤 카드에 할 일. */
  settle: () => void;
}

/** 카드의 도면을 띄우고 주문 줄과 판정 막대를 붙인다. 볼 도면이 없으면 하던 것을 그대로 둔다. */
export function openCard(thumb: Element): void {
  const files = filesOf(thumb);
  if (!files.length) return;
  showFiles(files);
  const card = thumb.closest(CARD);
  const viewer = document.getElementById('global-image-viewer');
  const footer = document.getElementById('global-viewer-footer');
  if (!card || !viewer || !footer) return;
  viewer.append(makeOrderLine(card));
  const bar = makeBar(card, (e) => { onPress(e, card); });
  if (bar) footer.append(bar);
}

function goNext(next: Element | null): void {
  if (next) {
    openCard(thumbOf(next));
    return;
  }
  closeViewer();
  notify('이 목록의 확정 대기 도면을 모두 검토했습니다 — 다음 페이지에서 계속하세요');
}

function logFailure(card: Element, error: unknown): void {
  console.error('[foms-drawing-review]', card.getAttribute('data-order-id'), error);
}

async function judge(card: Element, { path, payload, done, settle }: Judgment): Promise<void> {
  const next = nextWaiting(card);
  lockBar(true);
  try {
    const { ok, message } = await postJudgment(`/api/orders/${card.getAttribute('data-order-id')}/${path}`, payload, done);
    if (ok) {
      settle();
      goNext(next);
    }
    notify(message);
  } catch (error) {
    notify('전송 실패 — 다시 시도');
    logFailure(card, error);
  } finally {
    lockBar(false);
  }
}

/** 고객컨펌이 끝난 주문은 다음 단계로 가므로 카드를 뺀다. */
function confirmCard(card: Element): void {
  void judge(card, {
    path: 'confirm-drawing-receipt', payload: {}, done: '고객컨펌 완료로 기록했습니다', settle: () => { card.remove(); },
  });
}

function returnCard(card: Element): void {
  const note = noteText();
  if (!note) {
    notify('수정 요청 사유를 입력하세요');
    return;
  }
  const key = shownKey();
  if (!key) {
    notify('대상 도면을 확인할 수 없습니다 — 뷰어를 다시 열어 주세요');
    return;
  }
  void judge(card, {
    path: 'request-revision', payload: { note, target_drawing_keys: [key] }, done: '수정 요청 전송 완료', settle: () => { markReturned(card); },
  });
}

const ACTS: Readonly<Record<string, (card: Element) => void>> = {
  confirm: confirmCard,
  revise: () => { showPanel(true); },
  cancel: () => { showPanel(false); },
  send: returnCard,
  skip: (card) => { goNext(nextWaiting(card)); },
};

function onPress(e: Event, card: Element): void {
  const button = closestOf(e, 'button');
  if (!button) return;
  e.preventDefault();
  try {
    const { act, chip } = button.dataset;
    if (chip) addReason(chip);
    else ACTS[act!]!(card);
  } catch (error) {
    notify('처리 중 오류가 발생했습니다');
    logFailure(card, error);
  }
}
