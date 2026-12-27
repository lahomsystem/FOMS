import { describe, expect, it } from 'vitest';
import { useHandClock } from '../ship_board/watched';
import type { Watch } from '../ship_board/watched';
import type { Reply } from '../support/server';
import { cut, json, page } from '../support/server';
import { LOGOS, inTurn, screenWith, setupScene, type } from './scenes';

useHandClock();

const FIRST = { id: 'a/1', name: '<b>가짜발주사</b>', src: '/static/a.png' };
const SECOND = { id: 'b2', name: '둘째', src: '/static/b.png' };
const listed = (...items: unknown[]): Reply => () => json({ success: true, data: { items } });
const NAME = '[data-ol-id="a/1"] .orderer-logo-name';
const ONE = `POST ${LOGOS}/a%2F1`;

const picture = (): File => new File(['그림'], '로고.png', { type: 'image/png' });

function pick(watch: Watch, selector: string, ...files: File[]): Promise<void> {
  const input = watch.find<HTMLInputElement>(selector);
  const chosen = new DataTransfer();
  files.forEach((file) => chosen.items.add(file));
  return watch.step(() => { input.files = chosen.files; input.dispatchEvent(new Event('change', { bubbles: true })); });
}

function rename(watch: Watch, name: string): Promise<void> {
  type(watch, NAME, name);
  return watch.step(() => watch.find(NAME).dispatchEvent(new Event('change')));
}

function addLogo(watch: Watch): Promise<void> {
  type(watch, '[data-ol-add] [name="name"]', '새 발주사');
  return watch.step(() => watch.find('[data-ol-add]').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })));
}

function tab(html: string | undefined): { status: string[]; names: (string | null | undefined)[]; buttons: number } {
  const holder = document.createElement('div');
  holder.innerHTML = html ?? '';
  const status = holder.querySelector('[data-ol-status]');
  return {
    status: [status?.textContent ?? '', status?.classList.contains('text-danger') ? '빨강' : '회색'],
    names: [...holder.querySelectorAll('[data-ol-list] > li')].map((row) => row.querySelector('img')?.alt ?? row.textContent),
    buttons: holder.querySelectorAll('[data-ol-list] button').length,
  };
}

describe('로고 목록', () => {
  it('열자마자 받아 그린다. 이름에 든 꺾쇠는 글자로 보인다', async () => {
    const { requests, steps, calls } = await setupScene({
      answers: (server) => server.on(`GET ${LOGOS}`, listed(FIRST, SECOND)), act: async () => undefined,
    });
    expect(requests).toHaveLength(1);
    expect(calls).toEqual([]);
    expect(tab(steps[0])).toEqual({ status: ['', '회색'], names: ['<b>가짜발주사</b> 로고', '둘째 로고'], buttons: 2 });
  });

  it.each<[string, Reply]>([['빈 목록', listed()], ['목록이 없는 답', () => json({ success: true, data: {} })]])(
    '%s 이면 등록된 것이 없다고 알린다', async (_, reply) => {
      const { html } = await setupScene({ answers: (server) => server.on(`GET ${LOGOS}`, reply), act: async () => undefined });
      expect(tab(html).names).toEqual(['등록된 발주사가 없습니다.']);
    });

  it('고칠 수 없는 계정에는 이름이 잠겨 있고 단추와 더하는 칸이 없다', async () => {
    const { html } = await setupScene({
      markup: screenWith((screen) => {
        screen.querySelector('#orderer-logos-root')?.setAttribute('data-can-edit', '0');
        screen.querySelector('[data-ol-add]')?.remove();
      }),
      answers: (server) => server.on(`GET ${LOGOS}`, listed(FIRST)),
      act: async (watch) => { watch.note('잠김', watch.find<HTMLInputElement>(NAME).disabled); },
    });
    expect(tab(html).buttons).toBe(0);
    expect(html).toContain('disabled');
  });

  it.each<[string, Reply, string]>([
    ['거절', () => json({ success: false, error: '못 읽습니다' }, 500), '못 읽습니다'],
    ['안내 글만 있는 거절', () => json({ message: '권한이 없습니다' }, 403), '권한이 없습니다'],
    ['까닭 없는 거절', () => json({ success: false }), '처리하지 못했습니다.'],
    ['로그인 화면', () => page(200), '네트워크 오류로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
    ['인터넷 끊김', () => cut, '네트워크 오류로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ])('목록을 못 받음(%s): 까닭을 빨갛게 적는다', async (_, reply, text) => {
    const { html } = await setupScene({ answers: (server) => server.on(`GET ${LOGOS}`, reply), act: async () => undefined });
    expect(tab(html)).toEqual({ status: [text, '빨강'], names: [], buttons: 0 });
  });
});

describe('로고 고치기', () => {
  const start = listed(FIRST, SECOND);

  it('이름을 바꾸면 이름만 보내고, 받은 목록으로 다시 그린다', async () => {
    const { calls, html } = await setupScene({
      answers: (server) => { server.on(`GET ${LOGOS}`, start); server.on(ONE, listed({ ...FIRST, name: '바꾼 이름' })); },
      act: (watch) => rename(watch, '바꾼 이름'),
    });
    expect(calls).toEqual([
      ['fetch', `${LOGOS}/a%2F1`, 'POST', 'same-origin', false, { 'X-Requested-With': 'XMLHttpRequest' }, 'FormData'],
      ['form', ['name', '바꾼 이름']],
    ]);
    expect(tab(html)).toEqual({ status: ['이름을 바꿨습니다.', '회색'], names: ['바꾼 이름 로고'], buttons: 1 });
  });

  it('그림을 고르면 그림만 보내고, 고르지 않고 닫으면 보내지 않는다', async () => {
    const { calls, steps } = await setupScene({
      answers: (server) => { server.on(`GET ${LOGOS}`, start); server.on(ONE, start); },
      act: async (watch) => {
        await pick(watch, '[data-ol-id="a/1"] input[type="file"]');
        await pick(watch, '[data-ol-id="a/1"] input[type="file"]', picture());
      },
    });
    expect(calls.map(([what]) => what)).toEqual(['fetch', 'form']);
    expect(calls[1]).toEqual(['form', ['file', '로고.png', 'image/png', 6]]);
    expect(tab(steps[2]).status).toEqual(['그림을 바꿨습니다.', '회색']);
  });

  it('지우기 전에 묻고, 그만두면 보내지 않는다', async () => {
    const scene = (confirms: boolean): ReturnType<typeof setupScene> => setupScene({
      confirms,
      answers: (server) => { server.on(`GET ${LOGOS}`, start); server.on(`DELETE ${LOGOS}/b2`, listed(FIRST)); },
      act: (watch) => watch.press('[data-ol-id="b2"] button'),
    });
    const stopped = await scene(false);
    expect(stopped.calls).toEqual([['confirm', "'둘째' 로고를 지울까요?"]]);
    const erased = await scene(true);
    expect(erased.calls[1]).toEqual(['fetch', `${LOGOS}/b2`, 'DELETE', 'same-origin', false, { 'X-Requested-With': 'XMLHttpRequest' }, null]);
    expect(tab(erased.html)).toMatchObject({ status: ['지웠습니다.', '회색'], names: ['<b>가짜발주사</b> 로고'] });
  });

  it.each<[string, Reply, string]>([
    ['거절', () => json({ success: false, error: '이미 있는 이름' }, 409), '이미 있는 이름'],
    ['인터넷 끊김', () => cut, '네트워크 오류로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'],
  ])('바꾸지 못함(%s): 까닭을 적고 목록을 새로 받아 옛 이름으로 되돌린다', async (_, reply, text) => {
    const { requests, html } = await setupScene({
      answers: (server) => { server.on(`GET ${LOGOS}`, start); server.on(ONE, reply); },
      act: (watch) => rename(watch, '바꾼 이름'),
    });
    expect(requests.map((sent) => sent.method)).toEqual(['GET', 'POST', 'GET']);
    expect(tab(html)).toMatchObject({ status: [text, '빨강'], names: ['<b>가짜발주사</b> 로고', '둘째 로고'] });
  });
});

describe('그림을 고른 칸', () => {
  it('보내고 나면 비워 둔다. 목록을 새로 못 받아 줄이 그대로여도 같은 그림을 다시 고를 수 있다', async () => {
    const { calls, requests } = await setupScene({
      answers: (server) => { server.on(`GET ${LOGOS}`, inTurn(listed(FIRST), () => cut)); server.on(ONE, () => cut); },
      act: async (watch) => {
        const input = '[data-ol-id="a/1"] input[type="file"]';
        await pick(watch, input, picture());
        watch.note('남은 그림', watch.find<HTMLInputElement>(input).files?.length);
        await pick(watch, input, picture());
      },
    });
    expect(calls).toContainEqual(['남은 그림', 0]);
    expect(requests.map((sent) => sent.method)).toEqual(['GET', 'POST', 'GET', 'POST', 'GET']);
  });
});

describe('로고 더하기', () => {
  it('이름과 그림을 보내고, 칸을 비우고, 받은 목록을 그린다', async () => {
    const { calls, html } = await setupScene({
      answers: (server) => server.on(`POST ${LOGOS}`, listed(SECOND)),
      act: async (watch) => {
        await pick(watch, '[data-ol-add] [name="file"]', picture());
        await addLogo(watch);
        watch.note('남은 이름', watch.find<HTMLInputElement>('[data-ol-add] [name="name"]').value);
      },
    });
    expect(calls).toEqual([
      ['fetch', LOGOS, 'POST', 'same-origin', false, { 'X-Requested-With': 'XMLHttpRequest' }, 'FormData'],
      ['남은 이름', ''],
      ['form', ['name', '새 발주사'], ['file', '로고.png', 'image/png', 6]],
    ]);
    expect(tab(html)).toMatchObject({ status: ['추가했습니다.', '회색'], names: ['둘째 로고'] });
  });

  it.each<[string, Reply]>([['거절', () => json({ success: false, error: '그림이 너무 큽니다' }, 400)], ['인터넷 끊김', () => cut]])(
    '더하지 못함(%s): 적은 이름을 남겨 두고, 다시 누르면 한 번 더 보낸다', async (_, reply) => {
      const { requests, calls, steps } = await setupScene({
        answers: (server) => server.on(`POST ${LOGOS}`, inTurn(reply, listed(SECOND))),
        act: async (watch) => {
          await addLogo(watch);
          watch.note('남은 이름', watch.find<HTMLInputElement>('[data-ol-add] [name="name"]').value);
          await addLogo(watch);
        },
      });
      expect(calls).toContainEqual(['남은 이름', '새 발주사']);
      expect(requests.map((sent) => sent.method)).toEqual(['GET', 'POST', 'POST']);
      expect(steps.slice(1).map((html) => tab(html).status[1])).toEqual(['빨강', '회색']);
    });

  it('메뉴 이동을 맡은 듣기가 문서에 있으면, 더할 때 그 듣기도 이 폼을 화면 이동으로 본다', async () => {
    const { calls } = await setupScene({
      answers: (server) => server.on(`POST ${LOGOS}`, listed(SECOND)),
      act: async (watch) => {
        document.addEventListener('submit', (event) => {
          const form = event.target as HTMLFormElement;
          if (form.hasAttribute('data-foms-erp-no-shell')) return;
          if ((form.getAttribute('method') || 'get').toLowerCase() === 'get') watch.note('화면 이동');
        }, true);
        await addLogo(watch);
      },
    });
    expect(calls.map(([what]) => what)).toEqual(['화면 이동', 'fetch', 'form']);
  });
});
