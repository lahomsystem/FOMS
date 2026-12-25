/**
 * 공장 태블릿 앱이 펜을 맡게 하는 다리. 앱이 그린 획을 판에 넣고, 판의 모습을 앱에 알린다.
 * 앱 화면에서만 받는 묶음이고, 화면이 갈려도 문서에 남는다. 쓰는 화면은 다른 묶음이라 값으로 가져오지 않고 그때그때 찾는다.
 */
import { ask, offer } from '../../shell/hub';
import { type PenTouch, penTouch } from '../lib/pen-links';
import { type AppMessage, PROTO, type TabletApp, post } from './native-app';
import { type Joined, isLocked, keepTelling, link, magnified, tell } from './native-board';
import { sendDiag } from './native-diag';
import { feed, isFeeding, takeStroke } from './native-stroke';
import { takeRecording } from './rec';
import type { Ink, InkBridge, InkObject, InkWatch } from './types';

interface TabletBridge extends InkBridge {
  state: () => { ready: boolean; open: boolean; lock: boolean; objs: InkObject[] | null };
}

function readMessage(sent: unknown): AppMessage | null {
  const message: unknown = typeof sent === 'string' ? JSON.parse(sent) : sent;
  return message && typeof message === 'object' ? message as AppMessage : null;
}

function onReady(message: AppMessage): void {
  if (message.proto !== PROTO) return;
  link.ready = true;
  link.app = message.app;
  takeRecording(message);
  if (link.board) tell(link.board);
  keepTelling();
}

const HEARD: Record<string, (message: AppMessage) => void> = {
  ready: onReady,
  // 녹화와 진단은 쓰는 화면이 닫혀 있어도 온다.
  rec: takeRecording,
  diag: (message) => sendDiag(message, link.app),
  stroke: (message) => { if (link.ready && link.board) takeStroke(link.board, message); },
  feed: (message) => { if (link.ready && link.board?.open) feed(link.board, message); },
};

/** 같은 문서에 남아 있는 옛 다리가 앱의 글을 받던 함수. */
let oldReceive: TabletApp['recv'];

/** 도면의 '최종 확인' 화면은 옛 다리를 쓴다. 녹화와 진단은 여기서 하므로 넘기지 않는다. 둘 다 넘기면 진단이 두 번 간다. */
function passToOld(message: AppMessage): void {
  if (message.t !== 'rec' && message.t !== 'diag') oldReceive?.(message.rec ? { ...message, rec: 0 } : message);
}

/** 앱이 부르는 자리다. 앱으로 오류를 던지지 않는다. */
function receive(sent: unknown): void {
  try {
    const message = readMessage(sent);
    if (!message) return;
    passToOld(message);
    HEARD[String(message.t)]?.(message);
  } catch { /* 읽을 수 없는 글이거나 한 획을 넣지 못했다. 다음 글은 받는다 */ }
}

/** 앱이 부를 자리는 하나뿐이다. 옛 다리가 가져갔으면 되찾고, 그 다리의 것은 이어서 부른다. */
function takeCalls(): void {
  const app = ask<TabletApp>('FomsTabletApp');
  if (!app || app.recv === receive) return;
  oldReceive = app.recv;
  app.recv = receive;
}

/** 앱이 맡은 펜인지. 앱이 넘겨준 사건과, 돋보기를 켠 동안 칸 밖에 댄 펜은 웹이 받는다. */
function takes(event: PointerEvent): boolean {
  const { ready, board } = link;
  return Boolean(event.pointerType === 'pen' && !isFeeding() && ready && board?.open && !isLocked(board) && !magnified());
}

let guarded: PenTouch | null = null;

/** 앱이 맡은 펜으로 웹이 따로 긋지 않게 막는다. 쓰는 중인 바로 그 펜은 끝까지 받는다. */
function guardTouch(): void {
  const touch = penTouch();
  if (!touch || touch === guarded) return;
  guarded = touch;
  const { down, move } = touch;
  touch.down = (event) => (takes(event) ? 'no' : down(event));
  touch.move = (event, active) => (takes(event) && active?.id !== event.pointerId ? 'ok' : move(event, active));
}

/** 판이 새로 열릴 때마다 그 판을 앱에 잇는다. */
function join(ink: Ink): InkWatch {
  const board: Joined = { ink, inside: ink.native(), open: false, locked: false, place: '', tool: '', magnified: '', seen: [] };
  takeCalls();
  guardTouch();
  link.board = board;
  keepTelling();
  return {
    takes,
    enabled: () => { tell(board); keepTelling(); },
    chosen: () => tell(board),
    closing: () => {
      if (board.open && link.ready) post({ t: 'close' });
      board.open = false;
      if (link.board === board) link.board = null;
    },
  };
}

function state(): ReturnType<TabletBridge['state']> {
  const { ready, board } = link;
  return { ready, open: Boolean(board?.open), lock: Boolean(board?.locked), objs: board ? board.ink.objects() : null };
}

/** 앱 화면이 아니면 아무것도 하지 않는다. 다시 불러도 한 번만 잇는다. */
export function startNative(): void {
  if (ask<TabletApp>('FomsTabletApp')?.proto !== PROTO || ask<InkBridge>('FomsPenNative')?.made) return;
  takeCalls();
  offer<TabletBridge>('FomsPenNative', { state, made: join });
  post({ t: 'hello', proto: PROTO });
}
