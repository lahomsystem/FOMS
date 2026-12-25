/** 옛 스크립트와 새 조각에 같은 화면을 주고 같은 일을 시켜, 보낸 요청과 남은 화면을 나란히 돌려준다. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { settled } from './screen';
import type { Sent, Server } from './server';
import { startServer } from './server';

export interface Scene {
  /** 문서에 붙일 화면. 뿌리는 첫 요소다. */
  markup: string;
  /** 옛 파일의 자리. 옛 화면이 싣던 차례대로 적는다. */
  oldScripts: string[];
  /** 새 조각을 켠다. */
  start: (root: HTMLElement) => void;
  /** 서버가 할 답을 정한다. */
  answers?: (server: Server) => void;
  /** 직원이 하는 일. */
  act: (root: HTMLElement) => Promise<void> | void;
}

export interface Outcome {
  requests: Sent[];
  /** 일을 마친 뒤 문서 몸통 전체. 뿌리 밖에 붙인 창도 들어간다. */
  html: string;
}

type Listening = [EventTarget, string, EventListenerOrEventListenerObject | null, boolean | AddEventListenerOptions | undefined];

/** 문서와 창에 건 듣기를 적어 두었다가 떼어 낸다. 옛 스크립트는 스스로 떼지 않아 다음 차례에도 남는다. */
function rememberListening(): () => void {
  const heard: Listening[] = [];
  const spies = [document, window].map((target: EventTarget) => {
    const add = target.addEventListener.bind(target);
    return vi.spyOn(target, 'addEventListener').mockImplementation((type, listener, options) => {
      heard.push([target, type, listener, options]);
      add(type, listener, options);
    });
  });
  return () => {
    for (const spy of spies) spy.mockRestore();
    for (const [target, type, listener, options] of heard) target.removeEventListener(type, listener, options);
  };
}

async function runOnce(scene: Scene, turnOn: (root: HTMLElement) => void): Promise<Outcome> {
  const names = new Set(Object.getOwnPropertyNames(window));
  localStorage.clear();
  sessionStorage.clear();
  const server = startServer();
  scene.answers?.(server);
  document.body.innerHTML = scene.markup;
  const root = document.body.firstElementChild;
  if (!(root instanceof HTMLElement)) throw new Error('화면의 첫 요소가 없습니다.');
  const stopListening = rememberListening();
  try {
    turnOn(root);
    await settled();
    await scene.act(root);
    await settled();
    return { requests: [...server.requests], html: document.body.innerHTML };
  } finally {
    stopListening();
    document.body.innerHTML = '';
    for (const name of Object.getOwnPropertyNames(window)) if (!names.has(name)) Reflect.deleteProperty(window, name);
  }
}

function runOldScripts(paths: string[]): void {
  for (const path of paths) new Function(readFileSync(path, 'utf8')).call(window);
}

/** 옛것을 먼저, 새것을 나중에 돌린다. 시험은 `expect(after).toEqual(before)` 로 견준다. */
export async function bothWays(scene: Scene): Promise<{ before: Outcome; after: Outcome }> {
  const before = await runOnce(scene, () => { runOldScripts(scene.oldScripts); });
  const after = await runOnce(scene, scene.start);
  return { before, after };
}
