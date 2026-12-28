/** 고친 도면을 보내는 조각들의 시험이 함께 쓰는 도구. 옛 스크립트와 새 엔트리를 같은 방법으로 싣는다. */

import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';

type Name = 'FomsAsRoomPush' | 'FomsFixPicks' | 'FomsFixSend' | 'FomsPenFinal';

const ENTRIES = {
  FomsAsRoomPush: { old: 'as-room-push', load: () => import('../../../frontend/drawing_base/fix/as-room-push-main') },
  FomsFixPicks: { old: 'drawing-fix-picks', load: () => import('../../../frontend/drawing_base/fix/picks-main') },
  FomsFixSend: { old: 'drawing-fix-send', load: () => import('../../../frontend/drawing_base/fix/send-main') },
  FomsPenFinal: { old: 'pen-final-ask', load: () => import('../../../frontend/drawing_base/fix/pen-final-main') },
};

/** 옛 스크립트가 부르는 이름으로 찾은 것. */
export function named<K extends Name>(name: K): NonNullable<Window[K]> {
  const found = window[name];
  if (!found) throw new Error(`window.${name} 이 없습니다.`);
  return found;
}

function forget(): void {
  const names = window as unknown as Record<string, unknown>;
  [...Object.keys(ENTRIES), 'fomsHub'].forEach((name) => { delete names[name]; });
}

/** 이름이 이미 있어도 그대로 두고 싣는다. */
export async function runAgain(side: '옛' | '새', name: Name): Promise<void> {
  const { old, load } = ENTRIES[name];
  if (side === '옛') { (new Function(readFileSync(`static/js/drawing/${old}.js`, 'utf8')) as () => void)(); return; }
  vi.resetModules();
  await load();
}

/** 처음부터 싣는다. 시험이 끝나면 문서와 이름을 비운다. */
export async function run<K extends Name>(side: '옛' | '새', name: K): Promise<NonNullable<Window[K]>> {
  forget();
  document.body.innerHTML = '';
  onTestFinished(() => {
    vi.restoreAllMocks();
    document.body.innerHTML = '';
    forget();
  });
  await runAgain(side, name);
  return named(name);
}

/** 브라우저가 묻는 창에 차례대로 답한다. 물어본 글을 적어 돌려주고, 답이 모자라면 시험을 멈춘다. */
export function answer<T>(kind: 'confirm' | 'prompt' | 'alert', ...answers: T[]): string[] {
  const asked: string[] = [];
  const had = window[kind];
  Object.assign(window, {
    [kind]: (text: string) => {
      asked.push(text);
      if (!answers.length) throw new Error(`답을 정하지 않은 ${kind} 입니다: ${text}`);
      return answers.shift();
    },
  });
  onTestFinished(() => { Object.assign(window, { [kind]: had }); });
  return asked;
}
