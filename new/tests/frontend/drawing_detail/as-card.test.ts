/** AS 도면 카드의 시작과 단추. 옛 스크립트와 새 엔트리를 같은 카드에서 눌러 견준다. */
import { describe, expect, it } from 'vitest';
import { need, textOf } from '../support/screen';
import { delayed, json, page } from '../support/server';
import { asCard, BUNDLE, choose, file, type Screen, sameScreen } from './card-screen';
import { calm, hung } from './document';

const SCRIPT = 'drawing/workbench-as';
const STATUS = '[data-dw-as-status]';
const FORM = '[data-dw-as-start-form]';
const CONTENT = '#dw-as-content';
const URL = '/api/orders/7%2F%EA%B0%80';
const DONE = json({ success: true, data: {} });
const STARTED = json({ success: true, data: { registered_as: true, reception_log_id: 31 } });
const WAIT = '잠시 뒤 다시 해 주세요.';

const act = (name: string): string => `[data-dw-as-act="${name}"]`;
const field = (selector: string): HTMLInputElement => need<HTMLInputElement>(document, selector);
const bodies = (screen: Screen): unknown[] => screen.sent().map(([, options]) => {
  const { body } = options as { body: unknown };
  return typeof body === 'string' ? JSON.parse(body) as unknown : body;
});

const asScreen = <T>(scene: (screen: Screen) => Promise<T>, html = (): string => asCard()): Promise<T> => sameScreen(async (screen) => {
  document.body.innerHTML = html();
  await screen.run(SCRIPT);
  return scene(screen);
});

async function submit(screen: Screen): Promise<void> {
  const event = new Event('submit', { bubbles: true, cancelable: true });
  need(document, FORM).dispatchEvent(event);
  screen.log.push(['낸다', event.defaultPrevented]);
  await calm();
  screen.look('낸 뒤');
}

function fill(content: string, memo = '', isToChannel = false): void {
  field(CONTENT).value = content;
  field('#dw-as-memo').value = memo;
  field('#dw-as-channel').checked = isToChannel;
}

/** 화면을 갈아 끼운다. 옮겨 간 화면에 카드가 없을 수도 있다. */
async function swap(screen: Screen, html: string): Promise<void> {
  document.body.innerHTML = html;
  await screen.run(SCRIPT);
}

describe('AS 도면 시작', () => {
  it('시작 창을 열면 첫 칸에 커서를 두고, 닫으면 감춘다', async () => {
    await asScreen(async (screen) => {
      await screen.press('#open-start');
      expect(need(document, FORM).className).toBe('dw-as-start');
      expect(document.activeElement?.id).toBe('dw-as-content');
      expect(hung.scrolled).toEqual(['dw-as-card', { block: 'nearest' }]);
      await screen.press('[data-dw-as-start-close]');
      expect(need(document, FORM).className).toBe('dw-as-start d-none');
    });
  });

  it.each([
    ['카드가 없다', '<button data-dw-as-start-open></button>'],
    ['시작 창이 없다', '<div id="dw-as-card"><button data-dw-as-start-open data-dw-as-act="confirm"></button></div>'],
    ['칸이 없다', '<div id="dw-as-card"><button data-dw-as-start-open></button><form class="d-none" data-dw-as-start-form></form></div>'],
    ['시작 창 밖의 닫기', '<div id="dw-as-card"><button data-dw-as-start-open data-dw-as-start-close></button></div>'],
  ])('열 것이 없어도 멈추지 않는다: %s', async (_, html) => {
    await asScreen(async (screen) => { await screen.press('[data-dw-as-start-open]'); }, () => html);
  });

  it('AS 내용이 비었으면 보내지 않고 그 칸으로 옮긴다', async () => {
    await asScreen(async (screen) => {
      fill('  \n ', '문짝');
      await submit(screen);
      expect(textOf(document, STATUS)).toBe('AS 내용을 적어 주세요.');
      expect(document.activeElement?.id).toBe('dw-as-content');
      expect(screen.sent()).toEqual([]);
    });
  });

  it('접수와 함께 시작하고 새로 읽는다', async () => {
    await asScreen(async (screen) => {
      screen.replies.push(STARTED);
      fill(' 문짝이 처졌어요 ', ' 경첩 ');
      await submit(screen);
      expect(screen.sent()).toEqual([[`${URL}/drawing/as/start`, {
        method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: '{"memo":"경첩","as_register":{"content":"문짝이 처졌어요"}}',
      }]]);
      expect(textOf(document, STATUS)).toBe('AS 도면을 시작했어요. [AS 도면 그리기]로 마법사를 여세요.');
      screen.wait(1199);
      expect(screen.count('새로 읽는다')).toBe(0);
      screen.wait(1);
      expect(screen.count('새로 읽는다')).toBe(1);
    });
  });

  it.each(['[data-dw-as-memo]', '[data-dw-as-photos]', '[data-dw-as-channel]'])('이미 접수한 주문이면 접수 내용은 보내지 않고, 없는 칸은 건너뛴다: %s', async (missing) => {
    await asScreen(async (screen) => {
      need(document, CONTENT).remove();
      need(document, missing).remove();
      screen.replies.push(STARTED, DONE);
      await submit(screen);
      expect(bodies(screen)[0]).toEqual({ memo: '' });
    });
  });

  it('이번에 접수한 것이 아니면 사진도 채널톡 접수도 보내지 않는다', async () => {
    await asScreen(async (screen) => {
      screen.replies.push(json({ success: true, registered_as: false, reception_log_id: 31 }));
      fill('문짝', '', true);
      choose('#dw-as-photos', [file('a.jpg')]);
      await submit(screen);
      expect(screen.sent()).toHaveLength(1);
    });
  });

  it('답의 바깥 칸에 적힌 접수도 알아본다. 접수 번호가 없으면 사진은 올리지 않는다', async () => {
    await asScreen(async (screen) => {
      screen.replies.push(json({ success: true, registered_as: true }), DONE);
      fill('문짝', '', true);
      choose('#dw-as-photos', [file('a.jpg')]);
      await submit(screen);
      expect(bodies(screen)[1]).toEqual({ order_id: null, push_kind: 'as' });
      expect(screen.sent()).toHaveLength(2);
    });
  });

  it.each([
    ['글', json({ success: false, error: '이미 시작했어요', message: '뒤의 글' }, 409), '이미 시작했어요'],
    ['message 칸', json({ success: false, message: '권한이 없어요' }, 403), '권한이 없어요'],
    ['묶음', json({ success: false, error: BUNDLE }, 500), BUNDLE.message],
    ['없음', json({ success: false }), `저장하지 못했어요. ${WAIT}`],
    ['빈 답', json(null), `저장하지 못했어요. ${WAIT}`],
    ['점검 화면', page(502), `저장하지 못했어요. ${WAIT}`],
    ['끊김', null, '인터넷 연결을 확인해 주세요.'],
  ])('시작하지 못하면 까닭을 적고 다시 낼 수 있다: %s', async (_, answer, text) => {
    await asScreen(async (screen) => {
      if (answer) screen.replies.push(answer);
      fill('문짝');
      await submit(screen);
      expect(textOf(document, STATUS)).toBe(text);
      expect(need(document, STATUS).className).toContain('text-danger');
      screen.wait(9000);
      expect(screen.count('새로 읽는다')).toBe(0);
      screen.replies.push(DONE);
      await submit(screen);
      expect(screen.sent()).toHaveLength(2);
    });
  });

  it('기다리는 동안 또 내도 한 번만 보낸다', async () => {
    await asScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      fill('문짝');
      await submit(screen);
      expect(textOf(document, STATUS)).toBe('저장하고 있어요…');
      await submit(screen);
      send(DONE);
      await calm();
      expect(screen.sent()).toHaveLength(1);
    });
  });
});

describe('시작할 때 딸린 사진과 채널톡 접수', () => {
  const photos = [file('a.png'), file('b.jpg'), file('c.jpg')];
  const small = file('a.jpg');

  it('사진을 줄여 차례대로 올리고, 못 줄이면 원본을 올린다', async () => {
    await asScreen(async (screen) => {
      const asked: unknown[] = [];
      hung.compressImageFile = (photo: File, options: unknown) => {
        asked.push([photo.name, options]);
        if (photo.name === 'b.jpg') throw new Error('바로 멈춤');
        return photo.name === 'c.jpg' ? Promise.reject(new Error('못 줄임')) : Promise.resolve(small);
      };
      screen.replies.push(STARTED, DONE, DONE, DONE);
      fill('문짝');
      choose('#dw-as-photos', photos);
      await submit(screen);
      expect(asked).toEqual(photos.map(({ name }) => [name, { quality: 0.8, pngToJpeg: true }]));
      expect(screen.sent().slice(1)).toEqual(['a.jpg', 'b.jpg', 'c.jpg'].map((sent, index) => [`${URL}/attachments`, {
        method: 'POST', credentials: 'same-origin', body: [['file', sent], ['category', 'as'], ['as_log_id', '31'], ['sort_order', String(index)]],
      }]));
      screen.wait(1200);
      expect(screen.count('새로 읽는다')).toBe(1);
    });
  });

  it('못 올린 장수를 안내 끝에 붙이고 읽을 틈을 더 준다', async () => {
    await asScreen(async (screen) => {
      screen.replies.push(STARTED, json({ success: false }, 413), page(502));
      fill('문짝');
      choose('#dw-as-photos', photos);
      await submit(screen);
      expect(textOf(document, STATUS)).toBe('AS 도면을 시작했어요. [AS 도면 그리기]로 마법사를 여세요. 사진 3장을 못 올렸어요. 주문 화면 AS 칸에서 다시 올려 주세요.');
      expect(need(document, STATUS).className).toContain('text-danger');
      screen.wait(4499);
      expect(screen.count('새로 읽는다')).toBe(0);
      screen.wait(1);
      expect(screen.count('새로 읽는다')).toBe(1);
    });
  });

  it.each([
    ['다 됐다', [DONE], 'AS 접수, AS 도면 시작, 채널톡 AS방 접수를 했어요.', 1200],
    ['채널톡이 안 됐다', [json({ success: false, message: '방이 없어요' })], 'AS 접수와 도면 시작은 됐어요. 채널톡 AS방 접수는 못 했어요: 방이 없어요 카드의 [채널톡 AS방에 접수 올리기]로 다시 보내 주세요.', 3500],
  ])('채널톡에도 접수한다: %s', async (_, replies, text, ms) => {
    await asScreen(async (screen) => {
      screen.replies.push(STARTED, ...replies);
      fill('문짝', '', true);
      await submit(screen);
      expect(bodies(screen)[1]).toEqual({ order_id: 7, push_kind: 'as' });
      expect(textOf(document, STATUS)).toBe(text);
      screen.wait(ms - 1);
      expect(screen.count('새로 읽는다')).toBe(0);
      screen.wait(1);
      expect(screen.count('새로 읽는다')).toBe(1);
    }, () => asCard('7'));
  });

  it.each([
    ['채널톡은 됐다', DONE, 4500],
    ['채널톡도 안 됐다', json({ success: false }), 6000],
  ])('사진이 안 올라갔으면 채널톡 안내 뒤에 붙인다: %s', async (_, reply, ms) => {
    await asScreen(async (screen) => {
      screen.replies.push(STARTED, json({ success: false }), reply);
      fill('문짝', '', true);
      choose('#dw-as-photos', [file('a.jpg')]);
      await submit(screen);
      expect(textOf(document, STATUS)).toContain(' 사진 1장을 못 올렸어요.');
      expect(need(document, STATUS).className).toContain('text-danger');
      screen.wait(ms - 1);
      expect(screen.count('새로 읽는다')).toBe(0);
      screen.wait(1);
      expect(screen.count('새로 읽는다')).toBe(1);
    });
  });

  it.each([
    ['사진도 채널톡도 없다', [], false, 1, 1],
    ['사진이 있다', photos, false, 1, 0],
    ['채널톡에 접수한다', [], true, 1, 0],
  ])('시작하는 사이 카드가 없는 화면으로 옮겼을 때: %s', async (_, chosen, isToChannel, sent, reloads) => {
    await asScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      fill('문짝', '', isToChannel);
      choose('#dw-as-photos', chosen);
      await submit(screen);
      await swap(screen, '<p>다른 화면</p>');
      send(STARTED);
      await calm();
      screen.wait(9000);
      expect([screen.sent().length, screen.count('새로 읽는다')]).toEqual([sent, reloads]);
    });
  });
});

describe('카드 단추', () => {
  it.each([
    ['transfer', 'AS 도면 4장을 영업 담당과 AS 담당에게 보내요.\n원래 최종 도면은 그대로예요.', 'transfer', ''],
    ['confirm', '이 AS 도면을 확인했어요. 도면팀에 알려요.', 'confirm', '확인했어요.'],
    ['cancel', 'AS 도면을 그만둬요. 함께 만든 AS 접수는 남아요.', 'cancel', 'AS 도면을 그만뒀어요.'],
  ])('%s: 물어보고 보낸다. 그만두면 보내지 않는다', async (name, question, path, text) => {
    await asScreen(async (screen) => {
      screen.agrees = false;
      await screen.press(act(name));
      expect(screen.sent()).toEqual([]);
      expect(field(act(name)).disabled).toBe(false);
      screen.agrees = true;
      screen.replies.push(DONE);
      await screen.press(act(name));
      expect((screen.log as unknown[][]).find(([what]) => what === '묻는다')).toEqual(['묻는다', question]);
      expect(screen.sent()).toEqual([[`${URL}/drawing/as/${path}`, expect.objectContaining({ body: '{}' })]]);
      expect(textOf(document, STATUS)).toBe(text);
      const ms = name === 'transfer' ? 1500 : 900;
      screen.wait(ms - 1);
      expect(screen.count('새로 읽는다')).toBe(0);
      screen.wait(1);
      expect(screen.count('새로 읽는다')).toBe(1);
    });
  });

  it('보내면 새로 읽기 전에 머리의 상태와 안내부터 바꾼다', async () => {
    await asScreen(async (screen) => {
      screen.replies.push(DONE);
      await screen.press(act('transfer'));
      expect(textOf(document, '[data-dw-as-state]')).toBe('보냈어요 · 확인 기다림');
      expect(need(document, '[data-dw-as-state]').className).toBe('dw-as-status is-transferred');
      expect(textOf(document, '[data-dw-as-note]')).toContain('보냈습니다. 요청 알림에 ‘완료’로');
    });
  });

  it('상태 · 안내 자리와 장수가 없어도 보낸다', async () => {
    await asScreen(async (screen) => {
      screen.replies.push(DONE);
      await screen.press(act('transfer'));
      screen.wait(1500);
      expect(screen.count('새로 읽는다')).toBe(1);
    }, () => '<div id="dw-as-card"><button data-dw-as-act="transfer"></button></div>');
  });

  it('고쳐 달라고 할 때는 칸을 열고, 까닭을 적어야 보낸다', async () => {
    await asScreen(async (screen) => {
      await screen.press(`${act('revision-open')} i`);
      expect(document.activeElement?.id).toBe('dw-as-revision-reason');
      field('#dw-as-revision-reason').value = '  ';
      field('#dw-as-revision-reason').blur();
      await screen.press(act('revision'));
      expect(textOf(document, STATUS)).toBe('무엇을 고쳐야 하는지 적어 주세요.');
      expect(document.activeElement?.id).toBe('dw-as-revision-reason');
      field('#dw-as-revision-reason').value = ' 폭을 줄여 주세요 ';
      screen.replies.push(DONE);
      await screen.press(act('revision'));
      expect(bodies(screen)).toEqual([{ reason: '폭을 줄여 주세요' }]);
      expect(textOf(document, STATUS)).toBe('고쳐 달라고 보냈어요.');
    });
  });

  it('고칠 까닭을 적는 자리가 없으면 안내만 한다', async () => {
    await asScreen(async (screen) => {
      await screen.press(act('revision-open'));
      await screen.press(act('revision'));
      expect(screen.sent()).toEqual([]);
    }, () => `<div id="dw-as-card"><button data-dw-as-act="revision-open"></button><button data-dw-as-act="revision"></button><p data-dw-as-status></p></div>`);
  });

  it('AS방에 접수를 다시 올린다', async () => {
    await asScreen(async (screen) => {
      screen.replies.push(DONE);
      await screen.press(act('channel'));
      expect(screen.sent()).toEqual([['/api/channel/push-manual', expect.objectContaining({ body: '{"order_id":7,"push_kind":"as"}' })]]);
      expect(textOf(document, STATUS)).toBe('채널톡 AS방에 접수를 올렸어요.');
    }, () => asCard('7'));
  });

  it('주문 번호가 없는 카드는 0 으로 보낸다', async () => {
    await asScreen(async (screen) => {
      await screen.press(act('channel'));
      expect(bodies(screen)).toEqual([{ order_id: 0, push_kind: 'as' }]);
    }, () => asCard(''));
  });

  it('보내지 못하면 까닭을 적고, 저장하는 동안 잠근 단추만 푼다', async () => {
    await asScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      const locked = (): number => document.querySelectorAll('#dw-as-card button:disabled').length;
      const before = locked();
      await screen.press(act('confirm'));
      expect(locked()).toBe(document.querySelectorAll('#dw-as-card button').length);
      send(json({ success: false, error: BUNDLE }, 500));
      await calm();
      screen.look('거절');
      expect(textOf(document, STATUS)).toBe(BUNDLE.message);
      expect([before, locked()]).toEqual([1, 1]);
    });
  });

  it('도면방으로 보낸 뒤 알리고, 못 보냈으면 그쪽이 적은 까닭을 그대로 둔다', async () => {
    await asScreen(async (screen) => {
      const answers = [false, false, true];
      const sent: unknown[] = [];
      hung.FomsAsRoomPush = {
        send: (id: unknown, { toast }: { toast(text: string, options?: { error: boolean }): void }) => {
          sent.push(id);
          if (sent.length === 1) toast('방이 없어요', { error: true });
          if (sent.length === 2) toast('보내는 중', undefined);
          return Promise.resolve(answers.shift());
        },
      };
      await screen.press(act('room'));
      expect([textOf(document, STATUS), need(document, STATUS).className]).toEqual(['방이 없어요', expect.stringContaining('text-danger')]);
      await screen.press(act('room'));
      expect([textOf(document, STATUS), need(document, STATUS).className]).toEqual(['보내는 중', expect.stringContaining('text-success')]);
      expect(field(act('room')).disabled).toBe(false);
      await screen.press(act('room'));
      expect(textOf(document, STATUS)).toBe('도면방에 [AS] AS 도면을 보냈어요.');
      expect(sent).toEqual(['7/가', '7/가', '7/가']);
    });
  });

  it('도면방 스크립트가 없거나 모르는 단추면 아무것도 하지 않는다', async () => {
    await asScreen(async (screen) => {
      await screen.press(act('room'));
      need(document, act('confirm')).setAttribute('data-dw-as-act', '');
      await screen.press('[data-dw-as-act=""]');
      expect(document.querySelector('[data-dw-as-locked]')).toBeNull();
    });
  });

  it('카드 밖의 단추와 사진은 맡지 않는다', async () => {
    await asScreen(async (screen) => {
      await screen.press('#act');
      await screen.press('#photo');
      expect(screen.count('묻는다') + screen.count('새 탭')).toBe(0);
    }, () => '<button id="act" data-dw-as-act="confirm"></button><button id="photo" data-dw-as-media="1"></button>');
  });

  it.each([['confirm', 1], ['transfer', 0]])('%s: 보내는 사이 카드가 없는 화면으로 옮겼을 때', async (name, reloads) => {
    await asScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      await screen.press(act(name));
      await swap(screen, '<p>다른 화면</p>');
      send(DONE);
      await calm();
      screen.wait(9000);
      expect(screen.count('새로 읽는다')).toBe(reloads);
    });
  });

  it('보내는 사이 다른 화면에 갔다 오면 새 카드는 잠기지 않고, 한 번 누르면 한 번만 보낸다', async () => {
    await asScreen(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply, DONE);
      await screen.press(act('confirm'));
      await swap(screen, '');
      await swap(screen, asCard());
      expect(document.querySelector('[data-dw-as-locked]')).toBeNull();
      await screen.press(act('confirm'));
      expect(screen.sent()).toHaveLength(2);
      send(json({ success: false, error: '늦은 거절' }));
      await calm();
      expect(textOf(document, STATUS)).toBe('늦은 거절');
      expect(field(act('confirm')).disabled).toBe(false);
    });
  });
});

describe('AS 사진', () => {
  it('작업실의 이미지 보기로 그 차례를 연다', async () => {
    await asScreen(async (screen) => {
      const opened: unknown[] = [];
      hung.openDrawingGatewayImageViewer = (...args: unknown[]) => { opened.push(args); };
      await screen.press('[data-dw-as-media] img');
      need(document, '[data-dw-as-media]').setAttribute('data-dw-as-media', '');
      await screen.press('[data-dw-as-media]');
      expect(opened).toEqual([['as_media', 2], ['as_media', 0]]);
    });
  });

  it('이미지 보기가 없으면 새 탭에 연다', async () => {
    await asScreen(async (screen) => {
      await screen.press('[data-dw-as-media]');
      need(document, '[data-dw-as-media]').removeAttribute('data-view-url');
      await screen.press('[data-dw-as-media]');
      expect((screen.log as unknown[][]).filter(([what]) => what === '새 탭')).toEqual([['새 탭', '/files/2', '_blank', 'noopener'], ['새 탭', '', '_blank', 'noopener']]);
    });
  });
});

describe('스위치를 바꾼 탭', () => {
  it('옛 파일 스크립트가 찾는 이름으로 카드를 다룰 수 있고, 카드가 없어도 멈추지 않는다', async () => {
    const read = await asScreen(async () => {
      const { card, base, lock, setStatus } = hung.FomsDrawingAsCard as Record<string, (...args: unknown[]) => unknown>;
      const before = base?.();
      document.body.innerHTML = '';
      lock?.(true);
      setStatus?.('글', true);
      return [before, base?.(), card?.()];
    });
    expect(read).toEqual([URL, '', null]);
  });

  it.each([[['옛', '새']], [['새', '옛']]] as const)('두 스크립트가 함께 있어도 한 번만 보낸다: %j', async (sides) => {
    await sameScreen(async (screen) => {
      document.body.innerHTML = asCard();
      for (const side of sides) await screen.load(side, SCRIPT);
      screen.replies.push(DONE);
      await screen.press(act('confirm'));
      expect(screen.sent()).toHaveLength(1);
    });
  });
});
