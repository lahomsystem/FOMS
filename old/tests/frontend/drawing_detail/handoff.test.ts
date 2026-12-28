/** 휴대폰 작업실 상세의 단추. 옛 스크립트와 새 엔트리를 같은 화면에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { BUNDLE } from './card-screen';
import { calm, hung } from './document';
import { type CardScreen, piece, sameCards } from './transfer-screen';

const HANDOFF = 'foms/drawing-handoff';
const FAILED = '반영 체크 저장에 실패했습니다.';
const BROKEN = '반영 체크 저장 중 오류가 발생했습니다. 잠시 후 다시 눌러 주세요.';
const CHECK = '[data-drawing-handoff-action="revision-check"]';

interface Photo { view_url?: string; filename?: string; key?: string; download_url?: string }

const FILES: Photo[] = [{ view_url: '/v/1', key: 'k1', filename: '거실.png' }, { view_url: '/v/2', key: 'k2', filename: '안방.png' }, { view_url: '/v/3', filename: '주방.png' }];

const picture = (id: string, url: string, key = '', more = ''): string => (
  `<button type="button" id="${id}" data-drawing-handoff-open="current" data-handoff-view-url="${url}" data-handoff-key="${key}" ${more}><i id="${id}-in"></i></button>`
);

/** 템플릿의 도면 · 도면방 · 참고 사진 · 반영 체크 단추에 값을 채운 휴대폰 화면. */
function phone(files: string | null = JSON.stringify(FILES)): string {
  const part = (from: string, to: string): HTMLElement => piece('workbench_mobile_handoff', from, to);
  const canvas = need(part('<button type="button" class="foms-drawing-viewer__canvas"', '</div>'), 'button');
  canvas.id = 'big';
  canvas.setAttribute('data-handoff-view-url', '/v/2');
  canvas.setAttribute('data-handoff-key', 'k2');
  const refs = part('<div class="foms-drawing-thread__refs"', '{% if event.files %}');
  const ref = need(refs, '[data-drawing-handoff-open]');
  ['/r/1', '', '/r/2'].forEach((url, index) => {
    const made = ref.cloneNode(true) as HTMLElement;
    made.id = `ref-${index + 1}`;
    made.setAttribute('data-handoff-view-url', url);
    made.setAttribute('data-handoff-filename', url && `참고${index + 1}.png`);
    ref.before(made);
  });
  ref.remove();
  const check = need(part('<button type="button" class="foms-btn foms-btn--sm"\n              data-drawing-handoff-action="revision-check"', '{% endif %}\n          </div>'), 'button');
  Object.entries({ 'data-order-id': '7/가', 'data-request-at': '2026-12-25T10:00:00', 'data-by-user-id': '12', 'data-next-checked': 'true' })
    .forEach(([name, value]) => check.setAttribute(name, value));
  const push = need(part('<button type="button" class="foms-btn foms-btn--sm foms-drawing-viewer__push"', '</div>'), 'button');
  push.removeAttribute('disabled');
  const shell = document.createElement('div');
  shell.className = 'foms-drawing-handoff';
  if (files !== null) shell.setAttribute('data-foms-drawing-handoff-files', files);
  shell.innerHTML = `${canvas.outerHTML}${push.outerHTML}${refs.innerHTML}${check.outerHTML}
    ${['confirm', 'cancel', 'cancel-revision', 'unknown'].map((name) => `<button type="button" data-drawing-handoff-action="${name}">${name}</button>`).join('')}
    <button type="button" id="ask-revision" data-drawing-handoff-action="revision" data-drawing-key="k2">수정 요청</button>
    ${picture('no-key', '/v/3')}${picture('alone', '/v/9', 'k9', 'data-handoff-filename="혼자.png" data-handoff-download-url="/d/9"')}${picture('empty', '')}`;
  return shell.outerHTML;
}

const PC = `<button id="btn-confirm-receipt"></button><button id="btn-cancel-transfer"></button><button id="btn-cancel-revision"></button><button id="dw-btn-drawing-room-push"></button>
  <div id="dw-revision-target-cards">${['k1', 'k2'].map((key) => `<div class="drawing-target-card" id="card-${key}"><input type="checkbox" class="revision-target-checkbox" value="${key}"></div>`).join('')}
  <div class="drawing-target-card selected" id="card-none"></div></div>`;

const handoff = <T>(scene: (screen: CardScreen) => Promise<T>, html = phone() + PC): Promise<T> => sameCards(async (screen) => {
  fill(screen, html);
  showPhone(true);
  hung.GlobalImageViewer = { open: (files: Photo[], index: number) => { screen.log.push(['크게 본다', JSON.parse(JSON.stringify(files)), index]); } };
  await screen.run(HANDOFF);
  return scene(screen);
});

/** 화면을 넣고, 숨은 PC 단추가 눌린 것을 적는다. */
function fill(screen: CardScreen, html: string): void {
  document.body.innerHTML = html;
  document.querySelectorAll('body > button').forEach((button) => button.addEventListener('click', () => { screen.log.push(['PC 단추', button.id]); }));
}

/** 휴대폰 화면이 보이는지. 넓은 화면에서는 숨어 있다. happy-dom 에는 이 값이 없다. */
function showPhone(isShown: boolean): void {
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', { configurable: true, get: () => (isShown ? document.body : null) });
}

const logged = (screen: CardScreen, what: string): unknown[][] => (screen.log as unknown[][]).filter(([name]) => name === what).map((line) => line.slice(1));
const opened = (screen: CardScreen): unknown[][] => logged(screen, '크게 본다');
const names = (photos: unknown): unknown[] => (photos as Photo[]).map(({ filename }) => filename);

describe('크게 보기', () => {
  it('이 주문의 도면을 모두 넘겨 누른 도면부터 본다', async () => {
    await handoff(async (screen) => {
      await screen.press('#big img, #big i, #big');
      await screen.press('#no-key-in');
      expect(opened(screen)).toEqual([[FILES, 1], [FILES, 2]]);
      expect(logged(screen, '누른다').every(([, isPrevented]) => isPrevented)).toBe(true);
    });
  });

  it('주소가 새로 바뀐 도면도 key 로 찾는다', async () => {
    await handoff(async (screen) => {
      need(document, '#big').setAttribute('data-handoff-view-url', '/v/2?new');
      await screen.press('#big');
      expect(opened(screen)).toEqual([[FILES, 1]]);
    });
  });

  it('참고 사진은 그 말풍선의 사진끼리 넘겨 본다', async () => {
    await handoff(async (screen) => {
      await screen.press('#ref-3');
      expect(opened(screen)).toHaveLength(1);
      expect(names(opened(screen)[0]?.[0])).toEqual(['참고1.png', '참고3.png']);
      expect(opened(screen)[0]?.[1]).toBe(1);
    });
  });

  it('목록에 없는 도면은 한 장만 본다', async () => {
    await handoff(async (screen) => {
      await screen.press('#alone');
      expect(opened(screen)).toEqual([[[{ view_url: '/v/9', download_url: '/d/9', filename: '혼자.png', key: 'k9' }], 0]]);
    });
  });

  it.each([['없다', null], ['비었다', ''], ['읽을 수 없다', '[{'], ['목록이 아니다', '{"view_url":"/v/2"}'], ['빈 목록이다', '[]']])('도면 목록이 %s: 누른 것만 본다', async (_, files) => {
    await handoff(async (screen) => {
      const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
      await screen.press('#big');
      expect(warn).toHaveBeenCalledTimes(files === '[{' ? 1 : 0);
      expect(opened(screen)).toEqual([[[{ view_url: '/v/2', download_url: '', filename: 'drawing', key: 'k2' }], 0]]);
    }, phone(files));
  });

  it('주소가 없거나 사진 창이 없으면 아무 일도 없다', async () => {
    await handoff(async (screen) => {
      await screen.press('#empty');
      expect(opened(screen)).toEqual([]);
      delete hung.GlobalImageViewer;
      await screen.press('#big');
      expect(opened(screen)).toEqual([]);
    });
  });
});

describe('PC 단추 대신 누르기', () => {
  it.each([
    ['confirm', 'btn-confirm-receipt'], ['cancel', 'btn-cancel-transfer'], ['cancel-revision', 'btn-cancel-revision'], ['drawing-room-push', 'dw-btn-drawing-room-push'],
  ])('%s', async (action, id) => {
    await handoff(async (screen) => {
      await screen.press(`[data-drawing-handoff-action="${action}"]`);
      expect(logged(screen, 'PC 단추')).toEqual([[id]]);
    });
  });

  it('PC 단추가 없거나 모르는 단추면 아무 일도 없다', async () => {
    await handoff(async (screen) => {
      await screen.press('[data-drawing-handoff-action="unknown"]');
      need(document, '#btn-cancel-transfer').remove();
      await screen.press('[data-drawing-handoff-action="cancel"]');
      document.body.insertAdjacentHTML('beforeend', '<b id="other"></b>');
      await screen.press('#other');
      expect(logged(screen, 'PC 단추')).toEqual([]);
      expect(logged(screen, '누른다').map(([, isPrevented]) => isPrevented)).toEqual([true, true, false]);
    });
  });
});

describe('수정 요청할 도면', () => {
  it('보던 도면만 골라 두고, 창을 여는 일은 막지 않는다', async () => {
    await handoff(async (screen) => {
      need<HTMLInputElement>(document, '#card-k1 input').checked = true;
      need(document, '#card-k1').classList.add('selected');
      await screen.press('#ask-revision');
      expect(Array.from(document.querySelectorAll('.drawing-target-card.selected'), ({ id }) => id)).toEqual(['card-k2']);
      expect(Array.from(document.querySelectorAll<HTMLInputElement>('.revision-target-checkbox'), ({ checked }) => checked)).toEqual([false, true]);
      expect(logged(screen, '누른다')).toEqual([['#ask-revision', false]]);
    });
  });

  it('보던 도면이 없으면 골라 둔 것을 그대로 둔다', async () => {
    await handoff(async (screen) => {
      need(document, '#ask-revision').setAttribute('data-drawing-key', '');
      await screen.press('#ask-revision');
      expect(document.querySelectorAll('.drawing-target-card.selected')).toHaveLength(1);
    });
  });
});

describe('반영 체크', () => {
  it('저장하고 새로 읽는다. 그사이 또 눌러도 한 번만 보낸다', async () => {
    await handoff(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(CHECK);
      need(document, `${CHECK} i, ${CHECK} span`).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      late.send(json({ success: true }));
      await calm();
      expect(screen.sent()).toEqual([['/api/orders/7%2F%EA%B0%80/request-revision-check', {
        method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: '{"request_at":"2026-12-25T10:00:00","by_user_id":12,"checked":true}',
      }]]);
      expect(screen.count('새로 읽는다')).toBe(1);
      expect(need<HTMLButtonElement>(document, CHECK).disabled).toBe(true);
    });
  });

  it('누가 요청했는지 모르면 비워 보내고, 풀 때는 아니라고 보낸다', async () => {
    await handoff(async (screen) => {
      need(document, CHECK).setAttribute('data-by-user-id', '');
      need(document, CHECK).setAttribute('data-next-checked', 'false');
      screen.replies.push(json({ success: true }));
      await screen.press(CHECK);
      expect((screen.sent()[0]?.[1] as { body: string }).body).toBe('{"request_at":"2026-12-25T10:00:00","by_user_id":null,"checked":false}');
    });
  });

  it.each([
    ['까닭이 글', json({ success: false, message: '권한이 없어요' }, 403), '권한이 없어요'],
    ['까닭이 묶음', json({ success: false, message: BUNDLE }, 500), BUNDLE.message],
    ['까닭이 다른 칸에만', json({ success: false, error: '막혔어요' }, 400), FAILED],
    ['까닭 없음', json({}), FAILED],
    ['인터넷 끊김', () => cut(), BROKEN],
    ['JSON 이 아님', page(502), BROKEN],
  ])('저장하지 못하면 까닭을 알리고 다시 누를 수 있다: %s', async (_, answer, text) => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    await handoff(async (screen) => {
      screen.replies.push(answer);
      await screen.press(CHECK);
      expect(screen.toasts).toEqual([text]);
      expect(need<HTMLButtonElement>(document, CHECK).disabled).toBe(false);
      delete hung.fomsShowToast;
      screen.replies.push(answer);
      await screen.press(CHECK);
      expect(screen.toasts).toEqual([text, text]);
      expect(screen.count('경고 창')).toBe(1);
      expect(screen.count('새로 읽는다')).toBe(0);
    });
    error.mockRestore();
  });

  it.each(['data-order-id', 'data-request-at'])('%s 이 비었으면 보내지 않는다', async (name) => {
    await handoff(async (screen) => {
      need(document, CHECK).setAttribute(name, '');
      await screen.press(CHECK);
      expect(screen.sent()).toEqual([]);
      expect(need<HTMLButtonElement>(document, CHECK).disabled).toBe(false);
    });
  });
});

describe('짚어 준 수정 요청으로 옮기기', () => {
  const MARKED = '<div class="foms-drawing-handoff"><p class="foms-drawing-thread__msg" id="plain"></p><p class="foms-drawing-thread__msg is-highlight" id="marked"></p></div>';

  it.each([[MARKED, true, ['marked', { block: 'center' }]], [MARKED, false, undefined], [phone(), true, undefined], ['<p class="foms-drawing-thread__msg is-highlight"></p>', true, undefined]])('화면이 들어올 때 옮긴다 %#', async (html, isShown, landed) => {
    await sameCards(async (screen) => {
      document.body.innerHTML = phone();
      await screen.run(HANDOFF);
      expect(hung.scrolled).toBeUndefined();
      document.body.innerHTML = html;
      showPhone(isShown);
      await screen.run(HANDOFF);
      const [name, options] = (hung.scrolled ?? []) as [string?, unknown?];
      expect(landed ? [name, options] : hung.scrolled).toEqual(landed);
    });
  });
});

/** 옛 스크립트에는 한 번만 묶는 표시가 없어 화면을 갈아 끼울 때마다 듣기가 하나씩 는다. 새것은 한 번만 일하게 일부러 다르게 했다. */
describe('화면을 갈아 끼운 뒤', () => {
  const visit = async (times: number, sides: readonly ('옛' | '새')[] | null): Promise<{ 옛: unknown; 새: unknown }> => {
    const counts: Record<string, unknown> = {};
    await sameCards(async (screen) => {
      showPhone(true);
      hung.GlobalImageViewer = { open: () => { screen.log.push(['크게 본다']); } };
      for (let at = 0; at < times; at += 1) {
        fill(screen, phone() + PC);
        await screen.load(sides?.[at] ?? screen.side, HANDOFF);
      }
      screen.replies.push(json({ success: true }));
      for (const selector of ['#big', '[data-drawing-handoff-action="cancel"]', CHECK]) need(document, selector).click();
      await calm();
      need(document, '#ask-revision').click();
      counts[screen.side] = [screen.count('크게 본다'), screen.count('PC 단추'), screen.sent().length];
      expect(need(document, '#card-k2').classList.contains('selected')).toBe(true);
      if (!sides) {
        screen.log.length = 0;
        // 새것은 몇 번을 들러도 창에 듣기를 하나만 건다.
        if (screen.side === '새') expect(vi.mocked(window.addEventListener).mock.calls.filter(([what]) => what === 'click')).toHaveLength(1);
      }
    });
    return counts as { 옛: unknown; 새: unknown };
  };

  it('옛것은 들른 만큼 겹쳐 일하고 새것은 한 번만 일한다', async () => {
    expect(await visit(1, null)).toEqual({ 옛: [1, 1, 1], 새: [1, 1, 1] });
    expect(await visit(3, null)).toEqual({ 옛: [3, 3, 1], 새: [1, 1, 1] });
  });

  it.each([['옛', '새'], ['새', '옛'], ['새', '옛', '새']] as const)('스위치를 바꾼 탭에서도 한 번만 일한다: %s → %s', async (...sides) => {
    expect(await visit(sides.length, sides)).toEqual({ 옛: [1, 1, 1], 새: [1, 1, 1] });
  });
});
