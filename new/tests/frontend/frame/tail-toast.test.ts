/** 잠깐 뜨는 안내 글과 htmx 설정이 옛것과 똑같은지 본다. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type Player, type Script, START, clear, htmxPair, last, page, put, same, toastPair, useFakeClock } from './tail_player';

const FLASH = 'foms_flash_toast';
const nothing: Script = () => undefined;

beforeEach(useFakeClock);
afterEach(() => { clear(); vi.useRealTimers(); });

/** Alpine 흉내. 켜면 `alpine:init` 을 알린다. */
function startAlpine(player: Player): Record<string, any> {
  const kept: Record<string, any> = {};
  put(window, 'Alpine', {
    store: (name: string, value?: unknown) => { if (value) kept[name] = value; return kept[name]; },
    data: (name: string, make: unknown) => { kept[name] = make; },
  });
  player.fire(document, 'alpine:init');
  return kept;
}

function look(player: Player, when: string): void {
  player.note(when, Array.from(document.querySelectorAll('#foms-kv-copy-toast'), (box) => box.outerHTML));
}

const flash = (value: unknown): Script => () => { sessionStorage.setItem(FLASH, typeof value === 'string' ? value : JSON.stringify(value)); };

describe('안내 글', () => {
  it('Alpine 이 없으면 글 상자를 하나 만들어 1.8초 보여 준다', async () => {
    const log = await same(toastPair, nothing, async (player) => {
      page.fomsShowToast('저장했습니다');
      look(player, '뜸');
      await player.pass(1000);
      page.fomsShowToast('');
      look(player, '다시 뜸');
      await player.pass(800);
      look(player, '첫 시계가 끔');
      await player.pass(1000);
      look(player, '끝');
    });
    expect(log[0]).toEqual(['뜸', ['<div id="foms-kv-copy-toast" class="foms-inline-toast is-visible">저장했습니다</div>']]);
  });

  it('Alpine 이 있으면 거기에 올려 2.2초 보여 준다', async () => {
    const log = await same(toastPair, nothing, async (player) => {
      const store = startAlpine(player).fomsToast;
      const see = (when: string): void => { player.note(when, store.message, store.visible, Boolean(store._timer)); };
      see('처음');
      page.fomsShowToast('  ');
      see('빈 글');
      page.fomsShowToast(' 저장했습니다 ');
      await player.pass(1000);
      page.fomsShowToast('또 저장했습니다');
      await player.pass(2199);
      see('아직');
      await player.pass(1);
      see('꺼짐');
      look(player, '상자는 안 만듦');
    });
    expect(log).toContainEqual(['아직', '또 저장했습니다', true, true]);
    expect(log).toContainEqual(['꺼짐', '또 저장했습니다', false, true]);
  });

  it('입력 확인은 칸마다 글을 적고 지운다', async () => {
    await same(toastPair, nothing, (player) => {
      const make = startAlpine(player).fomsWizardValidation;
      const [one, other] = [make(), make()];
      one.set('이름', '이름을 적어 주세요');
      player.note(one.has('이름'), one.has('전화'), other.has('이름'), one.errors);
      one.clear('전화');
      one.clear('이름');
      player.note(one.has('이름'), one.errors);
    });
  });

  it.each(['저장했습니다 ', '  ', ''])('새로 읽은 뒤 보여 줄 글을 적는다 — "%s"', async (text) => {
    const log = await same(toastPair, nothing, () => { page.fomsFlashToast(text); });
    expect(last(log)).toEqual(['남은 저장', text.trim() ? { [FLASH]: JSON.stringify({ m: '저장했습니다', t: START }) } : {}]);
  });

  it.each<[string, unknown, boolean]>([
    ['방금', { m: '저장했습니다', t: START }, true],
    ['15초', { m: '저장했습니다', t: START - 15000 }, true],
    ['15초 넘음', { m: '저장했습니다', t: START - 15001 }, false],
    ['시각 없음', { m: '저장했습니다' }, false],
    ['글 없음', { t: START }, false],
    ['빈 값', 'null', false],
    ['깨진 값', '{', false],
  ])('적어 둔 글을 한 번 보여 준다 — %s', async (_name, saved, shown) => {
    const log = await same(toastPair, flash(saved), async (player) => {
      await player.pass(149);
      look(player, '아직');
      await player.pass(1);
      look(player, '뜸');
    });
    expect(log[0]).toEqual(['아직', []]);
    expect((log[1]?.[1] as string[]).length).toBe(shown ? 1 : 0);
    expect(last(log)).toEqual(['남은 저장', {}]);
  });

  it('문서를 읽는 중이면 다 읽은 뒤에 보여 준다', async () => {
    await same(toastPair, (player) => {
      put(document, 'readyState', 'loading');
      flash({ m: '저장했습니다', t: START })(player);
    }, async (player) => {
      await player.pass(1000);
      look(player, '읽는 중');
      player.ready();
      await player.pass(150);
      look(player, '다 읽음');
    });
  });

  it('여러 번 실려도 한 번만 건다', async () => {
    const log = await same(toastPair, (player) => {
      put(window, '__FOMS_ALPINE_STORE_BOUND', true);
      put(window, '__FOMS_ALPINE_FLASH_BOUND', true);
      flash({ m: '저장했습니다', t: START })(player);
    }, (player) => { player.note(Object.keys(startAlpine(player)), typeof page.fomsShowToast, typeof page.fomsFlashToast); });
    expect(log[0]).toEqual([[], 'function', 'function']);
    expect(last(log)?.[1]).toHaveProperty(FLASH);
  });

  it('건 뒤에는 옛 이름으로 표시를 세운다', async () => {
    await same(toastPair, nothing, (player) => { player.note(page.__FOMS_ALPINE_STORE_BOUND, page.__FOMS_ALPINE_FLASH_BOUND); });
  });

  it('저장소를 막아 둔 브라우저에서도 멈추지 않는다', async () => {
    await same(toastPair, () => {
      const refuse = (): never => { throw new Error('막힘'); };
      put(window, 'sessionStorage', { getItem: refuse, setItem: refuse, removeItem: refuse, clear: () => undefined });
    }, () => { page.fomsFlashToast('저장했습니다'); });
  });
});

describe('htmx 설정', () => {
  it.each([true, false])('htmx 가 있을 때만 바꾸고 머리글을 붙인다 — %s', async (loaded) => {
    const log = await same(htmxPair, () => {
      if (loaded) put(window, 'htmx', { config: { defaultSwapStyle: 'outerHTML', historyEnabled: true } });
    }, (player) => {
      player.ready();
      const detail = { headers: { Accept: '*/*' } };
      document.body.dispatchEvent(new CustomEvent('htmx:configRequest', { detail }));
      player.note(page.htmx?.config, detail.headers);
    });
    expect(log[0]?.[1]).toEqual(loaded ? { Accept: '*/*', 'X-Requested-With': 'foms-htmx' } : { Accept: '*/*' });
  });
});
