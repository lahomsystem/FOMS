/** 도면 보기 창이 옛것과 똑같이 열리고, 커지고, 옮겨지고, 내려받아지는지 본다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { cut, json, page as notJson, startServer, type Reply } from '../support/server';
import { type Player, clear, last, page, put, same, tailPair, useFakeClock } from './tail_player';

const DRAWING = 'https://files.test/drawing.png';

beforeEach(useFakeClock);
afterEach(() => { clear(); vi.useRealTimers(); });

const image = (): HTMLImageElement => need<HTMLImageElement>(document, '#blueprint-viewer-img');
const modal = (): HTMLElement => need(document, '#blueprintViewerModal');

function look(player: Player, when: string): void {
  const { transform, transformOrigin, cursor } = image().style;
  player.note(when, transform, transformOrigin, cursor, image().getAttribute('src'), need(document, '#blueprint-download-btn').style.display);
}

/** 부트스트랩 창 흉내. */
function withBootstrap(player: Player): void {
  player.user.signedIn = false;
  put(window, 'bootstrap', {
    Modal: class {
      constructor(private readonly element: Element) { player.note('창을 만듦', element.id); }
      show(): void { this.element.classList.add('show'); player.note('창을 엶'); }
    },
  });
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function click(this: HTMLAnchorElement) {
    player.note('내려받음', this.getAttribute('href'), this.download, this.target, this.isConnected);
  });
}

function answer(reply: Reply): ReturnType<typeof startServer> {
  const server = startServer();
  server.on('GET /api/orders/7/blueprint', reply);
  return server;
}

async function open(player: Player): Promise<void> {
  player.ready();
  page.openBlueprintViewer(7);
  await player.pass();
}

function roll(player: Player, deltaY: number, clientX = 130, clientY = 90): void {
  const event = player.fire(image(), 'wheel', { deltaY, clientX, clientY });
  look(player, `굴림 ${event.defaultPrevented}`);
}

function drag(player: Player): void {
  player.fire(document, 'mousemove', { clientX: 1, clientY: 1 });
  look(player, '누르기 전');
  player.note('막음', player.fire(image(), 'mousedown', { button: 0, clientX: 10, clientY: 20 }).defaultPrevented);
  player.fire(document, 'mousemove', { clientX: 45, clientY: -3 });
  look(player, '끄는 중');
  player.fire(document, 'mouseup');
  player.fire(document, 'mousemove', { clientX: 400, clientY: 400 });
  look(player, '놓은 뒤');
}

describe('도면 보기 창', () => {
  it('도면을 받아 창을 열고, 닫으면 처음으로 돌린다', async () => {
    const server = answer(() => json({ success: true, url: DRAWING }));
    const log = await same(tailPair, withBootstrap, async (player) => {
      await open(player);
      look(player, '엶');
      roll(player, -1);
      image().onload?.(new Event('load'));
      look(player, '그림이 옴');
      need(document, '#blueprint-download-btn').click();
      player.fire(modal(), 'hidden.bs.modal');
      look(player, '닫음');
      page.downloadBlueprint();
    });
    expect(server.sentTo('GET /api/orders/7/blueprint')).toHaveLength(2);
    expect(log).toContainEqual(['내려받음', DRAWING, 'blueprint_7.jpg', '_blank', true]);
    expect(log).toContainEqual(['엶', 'translate(0px, 0px) scale(1)', 'center center', '', DRAWING, 'inline-block']);
    expect(last(log, 2)).toEqual(['알림', '다운로드할 도면이 없습니다.']);
  });

  it.each<[string, Reply, string]>([
    ['도면 없음', () => json({ success: false }), '도면이 없습니다.'],
    ['주소가 빔', () => json({ success: true, url: '' }), '도면이 없습니다.'],
    ['서버 오류 화면', () => notJson(500), '도면을 불러올 수 없습니다.'],
    ['인터넷 끊김', () => cut, '도면을 불러올 수 없습니다.'],
  ])('못 여는 까닭을 알린다 — %s', async (_name, reply, text) => {
    answer(reply);
    const log = await same(tailPair, withBootstrap, open);
    expect(log).toContainEqual(['알림', text]);
  });

  it('부트스트랩이 없으면 못 불러왔다고 알린다', async () => {
    answer(() => json({ success: true, url: DRAWING }));
    // 오류 글은 부르는 꼴마다 달라 알림만 견준다.
    const quiet = (player: Player): void => { player.user.signedIn = false; vi.spyOn(console, 'error').mockImplementation(() => undefined); };
    const log = await same(tailPair, quiet, open);
    expect(log).toContainEqual(['알림', '도면을 불러올 수 없습니다.']);
  });

  it.each(['', '1.25'])('마우스로 키우고 옮긴다 — 화면 크기 "%s"', async (zoom) => {
    answer(() => json({ success: true, url: DRAWING }));
    const before = (player: Player): void => {
      withBootstrap(player);
      if (zoom) document.documentElement.setAttribute('data-foms-ui-zoom', zoom);
      put(window, 'fomsUiZoom', () => Number(zoom) || 1);
    };
    const log = await same(tailPair, before, async (player) => {
      await open(player);
      vi.spyOn(need(document, '#blueprint-viewer-body'), 'getBoundingClientRect').mockReturnValue({ left: 10, top: 20, width: 200, height: 100 } as DOMRect);
      roll(player, -1);
      drag(player);
      for (let turn = 0; turn < 45; turn += 1) roll(player, -1, 33, 71);
      expect(image().style.transform).toContain('scale(5)');
      for (let turn = 0; turn < 50; turn += 1) roll(player, 1, 150, 12);
      expect(image().style.transform).toContain('scale(0.5)');
    });
    expect(log).toContainEqual(['막음', true]);
  });

  it('창이 닫혀 있거나 오른쪽 단추면 움직이지 않는다', async () => {
    const log = await same(tailPair, withBootstrap, (player) => {
      player.ready();
      roll(player, -1);
      drag(player);
      modal().classList.add('show');
      player.fire(image(), 'mousedown', { button: 2, clientX: 10, clientY: 20 });
      player.fire(document, 'mousemove', { clientX: 45, clientY: -3 });
      look(player, '오른쪽 단추');
      player.fire(image(), 'mousedown', { button: 0, clientX: 10, clientY: 20 });
      modal().classList.remove('show');
      player.fire(document, 'mousemove', { clientX: 45, clientY: -3 });
      player.fire(document, 'mouseup');
      look(player, '끌다가 닫힘');
    });
    expect(log[0]?.slice(0, 2)).toEqual(['굴림 false', '']);
    expect(last(log, 2)?.slice(0, 4)).toEqual(['끌다가 닫힘', '', '', 'grab']);
  });
});
