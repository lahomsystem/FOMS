/** 완료 확인 창의 부품을 옛 스크립트와 새 코드로 똑같이 열어, 남긴 일을 한 줄씩 적는다. 이름은 모두 지어낸 것이다. */

import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';
import template from '../../../templates/construction_home/gate/sheet.html?raw';
import { need, plainHtml, settled } from '../support/screen';
import { startServer } from '../support/server';
import type { Server } from '../support/server';

export type Side = 'old' | 'new';
export type VisitItems = typeof import('../../../frontend/construction_home/gate/visit-items');
export type Thumbs = typeof import('../../../frontend/construction_home/gate/thumbs');

interface OldVisitItems {
  mount: VisitItems['mountVisitItems'];
  remove: VisitItems['removeVisitItems'];
  blocked: VisitItems['visitBlocked'];
  leavesRemaining: VisitItems['leavesRemaining'];
  buttonLabel: VisitItems['visitButtonLabel'];
  extendBody: VisitItems['extendVisitBody'];
  isStale: VisitItems['isStaleVisit'];
  notifyVisit: VisitItems['notifyVisit'];
  TOAST_WAIT_MS: number;
}

interface OldThumbs {
  init: Thumbs['initThumbs'];
  add: Thumbs['addThumb'];
  done: Thumbs['finishThumb'];
  seed: Thumbs['seedThumbs'];
}

type OldNames = Window & { FomsVisitItems?: OldVisitItems; FomsCgateThumbs?: OldThumbs };

export const ORDER = '7';
export const TODAY = '2026-12-16';

/** 옛 스크립트가 문서에 건 듣기를 떼는 일. 새 코드 차례에 옛 듣기가 함께 돌면 견줄 수 없다. */
const undo: (() => void)[] = [];

export function closeOld(): void {
  for (const step of undo.splice(0)) step();
}

/** 옛 스크립트를 그대로 돌린다. */
function runOld(path: string): void {
  const listen = vi.spyOn(document, 'addEventListener');
  new Function(readFileSync(path, 'utf8').replace(/\r\n/g, '\n'))();
  const added = listen.mock.calls.slice();
  listen.mockRestore();
  undo.push(() => { for (const [name, listener] of added) document.removeEventListener(name, listener); });
  onTestFinished(closeOld);
}

export async function visitItemsOf(side: Side): Promise<VisitItems> {
  if (side === 'new') return import('../../../frontend/construction_home/gate/visit-items');
  const names = window as OldNames;
  delete names.FomsVisitItems;
  runOld('static/js/construction/foms-visit-items.js');
  const old = names.FomsVisitItems as unknown as OldVisitItems;
  return {
    mountVisitItems: old.mount, removeVisitItems: old.remove, visitBlocked: old.blocked, leavesRemaining: old.leavesRemaining,
    visitButtonLabel: old.buttonLabel, extendVisitBody: old.extendBody, isStaleVisit: old.isStale, notifyVisit: old.notifyVisit,
    TOAST_WAIT_MS: old.TOAST_WAIT_MS as VisitItems['TOAST_WAIT_MS'],
  };
}

/** 새 코드는 화면의 시작 파일을 처음부터 다시 돌려서 연다. */
async function thumbsOf(side: Side): Promise<Thumbs> {
  if (side === 'new') {
    vi.resetModules();
    await import('../../../frontend/construction_home/main');
    return import('../../../frontend/construction_home/gate/thumbs');
  }
  const names = window as OldNames;
  if (!names.FomsCgateThumbs) {
    runOld('static/js/construction/foms-cgate-thumbs.js');
    undo.push(() => { delete names.FomsCgateThumbs; });
  }
  const old = names.FomsCgateThumbs as unknown as OldThumbs;
  return { initThumbs: old.init, addThumb: old.add, finishThumb: old.done, seedThumbs: old.seed, bindThumbs: () => undefined };
}

export interface GateScreen {
  server: Server;
  /** 요청 · 알림 · 크게 보기 · 증빙 바뀜을 일어난 차례대로 적은 것. */
  log: string[];
  /** 요청마다의 머리글. */
  headers: Record<string, string>[];
  sheet(): HTMLElement;
  thumbs: Thumbs;
  /** 다른 화면으로 갔다가 돌아온다. */
  reopen(): Promise<void>;
}

function drawScreen(): void {
  document.body.innerHTML = `<div class="erp-construction-dashboard">${plainHtml(template)}</div>`;
  need(document, '[data-foms-cgate-sheet]').setAttribute('data-order-id', ORDER);
}

/** 서버로 가는 것과 직원에게 보이는 것을 모두 적는다. */
export function startLog(): { server: Server; log: string[]; headers: Record<string, string>[] } {
  const server = startServer();
  const log: string[] = [];
  const headers: Record<string, string>[] = [];
  const answer = window.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    log.push(`${init.method ?? 'GET'} ${url} ${init.credentials ?? '-'} ${String(init.body ?? '')}`);
    headers.push({ ...init.headers as Record<string, string> });
    return answer(url, init);
  });
  vi.stubGlobal('alert', (text: string) => { log.push(`알림 ${text}`); });
  return { server, log, headers };
}

/** `sender` 를 끄면 공용 저장 스크립트가 실리지 않은 화면이다. */
export async function openThumbs(side: Side, { sender = true } = {}): Promise<GateScreen> {
  const { server, log, headers } = startLog();
  vi.stubGlobal('GlobalImageViewer', { open: (photos: unknown, index: number) => { log.push(`크게 ${index} ${JSON.stringify(photos)}`); } });
  vi.stubGlobal('fomsMutationFetch', undefined);
  if (sender) runOld('static/js/foms/foms-write.js');
  drawScreen();
  const onEvidence = (sheet: HTMLElement, evidence: unknown): void => {
    log.push(`증빙 ${sheet.getAttribute('data-order-id')} ${sheet.isConnected} ${JSON.stringify(evidence)}`);
  };
  const screen: GateScreen = {
    server, log, headers,
    sheet: () => need(document, '[data-foms-cgate-sheet]'),
    thumbs: await thumbsOf(side),
    reopen: async () => {
      drawScreen();
      document.dispatchEvent(new Event('foms:main-content-swapped'));
      screen.thumbs = await thumbsOf(side);
      screen.thumbs.initThumbs(onEvidence);
      await settled();
    },
  };
  screen.thumbs.initThumbs(onEvidence);
  onTestFinished(() => { document.body.innerHTML = ''; });
  return screen;
}
