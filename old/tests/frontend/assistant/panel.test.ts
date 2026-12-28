/** AI 상담팀원 관리 화면. 옛 스크립트와 새 스크립트를 같은 화면에서 똑같이 눌러, 보낸 요청과 화면에 남은 것을 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, expect, it, vi } from 'vitest';
import { settled } from '../support/screen';
import { cut, json, page } from '../support/server';

const oldScript = readFileSync('static/js/admin/cs-agent-panel.js', 'utf8');
const BOUND = '__FOMS_CS_AGENT_PANEL_BOUND';
const FLASH = 'foms.csAgentPanel.flash';
const SCREEN = `
  <div data-cs-agent-panel data-loop-url="/loop" data-draft-url="/draft" data-settings-url="/settings" data-calc-check-url="/calc">
    <button id="stop" data-cs-loop="off"><b>비상 정지</b></button>
    <button id="again" data-cs-loop="on">다시 켜기</button>
    <div class="alert d-none cs-agent-message" data-cs-message></div>
    <button id="tab" data-bs-target="#cs-tab-brain">두뇌</button>
    <button id="tab-empty">이름 없는 탭</button>
    <button id="off" data-cs-draft="off" aria-pressed="true">끔</button>
    <button id="learn" data-cs-draft="learn" aria-pressed="false">배우기만</button>
    <button id="store" data-cs-draft="store" aria-pressed="false">저장만</button>
    <button id="memo" data-cs-draft="memo" aria-pressed="false">내부 메모</button>
    <button id="was-off" data-cs-draft="off" aria-pressed="false">끔</button>
    <button id="strange" data-cs-draft="처음 보는 값" aria-pressed="false">모름</button>
    <button id="calc" data-cs-calc-check>계산기 값 확인했어요</button>
    <button id="reload" data-cs-reload>새로고침</button>
    <button id="locked" disabled>잠김</button>
    <p id="plain">글</p>
    <form id="other"><button>다른 양식</button></form>
    <form id="settings" data-cs-settings data-version="4">
      <select data-setting="on" data-kind="bool"><option value="true" selected>켬</option></select>
      <select data-setting="off" data-kind="bool"><option value="false" selected>끔</option></select>
      <select data-setting="pages" data-kind="choice-number"><option value="2" selected>둘</option></select>
      <select data-setting="model" data-kind="choice"><option value="a" selected>에이</option></select>
      <input data-setting="cap" data-kind="money" value=" 1.50 ">
      <input data-setting="no_cap" data-kind="money" value="  ">
      <input data-setting="count" data-kind="int" value="3">
      <input data-setting="half" data-kind="int" value="1.5">
      <input data-setting="blank" data-kind="int" value=" ">
      <input data-setting="word" data-kind="int" value="셋" class="is-invalid">
      <input data-setting="later" data-kind="int" value="9" disabled>
      <button id="save">저장</button>
    </form>
  </div>`;

interface Scene {
  /** 서버가 줄 답. 안 적으면 저장이 된 것이다. */
  answer?: () => Response;
  /** 물음 창마다 누를 답. 다 쓰면 '확인'을 누른다. */
  confirms?: boolean[];
  hash?: string;
  /** 앞 화면이 남긴 저장 성공 글. */
  flash?: string;
  noStorage?: boolean;
  noTabs?: boolean;
  noBox?: boolean;
}

type Act = () => void;

const click = (id: string): Act => () => { document.getElementById(id)!.dispatchEvent(new MouseEvent('click', { bubbles: true })); };
const submit = (id: string): Act => () => { document.getElementById(id)!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); };
const showTab = (id: string): Act => () => { document.getElementById(id)!.dispatchEvent(new Event('shown.bs.tab', { bubbles: true })); };

const runOld = async (): Promise<void> => { new Function(oldScript)(); };
const runNew = async (): Promise<void> => {
  vi.resetModules();
  await import('../../../frontend/assistant/panel');
};

function leave(): void {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  Reflect.deleteProperty(window, BOUND);
  Reflect.deleteProperty(window, 'bootstrap');
  document.body.innerHTML = '';
  window.sessionStorage.clear();
  window.location.hash = '';
}

afterEach(leave);

/** 화면을 띄워 차례대로 누르고, 일어난 일을 온 차례대로 적어 돌려준다. */
async function play(run: () => Promise<void>, acts: Act[], scene: Scene, html = SCREEN): Promise<unknown[]> {
  leave();
  const seen: unknown[] = [];
  const confirms = [...(scene.confirms ?? [])];
  document.body.innerHTML = html;
  if (scene.noBox) document.querySelector('[data-cs-message]')!.remove();
  if (scene.flash) window.sessionStorage.setItem(FLASH, scene.flash);
  if (scene.hash) window.location.hash = scene.hash;
  const root = document.querySelector('[data-cs-agent-panel]');
  const look = (when: string): void => {
    seen.push([when, root && Array.from(root.querySelectorAll('[data-cs-message], button, [data-setting]'), (node) => [
      node.id || node.getAttribute('data-setting'), node.className, node.matches(':disabled'), node.getAttribute('data-cs-was-disabled'),
      node.matches('[data-cs-message]') ? node.textContent : '',
    ])]);
  };
  vi.stubGlobal('confirm', (text: string) => { seen.push(['물음', text]); return confirms.shift() ?? true; });
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    seen.push(['보냄', url, init]);
    look('보내는 동안');
    return (scene.answer ?? json({ success: true, data: { changed: true } }))();
  });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { seen.push(['다시 읽기']); });
  vi.spyOn(window.history, 'replaceState').mockImplementation((...words) => { seen.push(['주소', ...words]); });
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation((how) => { seen.push(['보이게 굴림', how]); });
  if (!scene.noTabs) {
    vi.stubGlobal('bootstrap', { Tab: { getOrCreateInstance: (button: Element) => ({ show: () => { seen.push(['탭', button.id]); } }) } });
  }
  if (scene.noStorage) {
    const blocked = (): never => { throw new Error('막힘'); };
    vi.stubGlobal('sessionStorage', { getItem: blocked, setItem: blocked, removeItem: blocked, clear: () => undefined });
  }

  await run();
  look('띄운 뒤');
  for (const act of acts) {
    act();
    look('누른 바로 뒤');
  }
  await settled();
  look('끝');
  seen.push(['남긴 글', scene.noStorage ? null : window.sessionStorage.getItem(FLASH)]);
  return seen;
}

/** 두 스크립트가 같은 일을 했는지 보고, 새 스크립트가 한 일을 돌려준다. */
async function bothDid(acts: Act[], scene: Scene = {}, html = SCREEN): Promise<unknown[]> {
  const old = await play(runOld, acts, scene, html);
  const now = await play(runNew, acts, scene, html);
  expect(now).toEqual(old);
  return now;
}

const names = (seen: unknown[]): unknown[] => seen.map((one) => (one as unknown[])[0]);
const messageIn = (seen: unknown[]): unknown => {
  const last = seen.filter((one) => (one as unknown[])[0] === '끝')[0] as [string, unknown[][]];
  const [, className, , , text] = last[1].find((row) => String(row[1]).includes('cs-agent-message'))!;
  return [String(className).split('alert-')[1], text];
};

const BUTTONS = ['stop', 'again', 'off', 'learn', 'store', 'memo', 'was-off', 'strange', 'calc', 'reload', 'locked', 'plain', 'tab'];

it.each(BUTTONS)('%s 을(를) 누르고 확인하면 같은 것을 보낸다', async (id) => {
  const seen = await bothDid([click(id)]);
  expect(names(seen).includes('보냄')).toBe(!['off', 'reload', 'locked', 'plain', 'tab'].includes(id));
});

it.each(BUTTONS)('%s 을(를) 누르고 취소하면 같은 자리에서 멈춘다', async (id) => {
  expect(names(await bothDid([click(id)], { confirms: [false] }))).not.toContain('보냄');
});

it('단추 안의 글을 눌러도 단추를 누른 것이다', async () => {
  const inside: Act = () => { document.querySelector('#stop b')!.dispatchEvent(new MouseEvent('click', { bubbles: true })); };
  expect(names(await bothDid([inside]))).toContain('보냄');
});

const ANSWERS: [string, () => Response, string, string][] = [
  ['저장됨', json({ success: true, data: { changed: true } }), 'success', '저장했어요. 다음 차례부터 적용돼요.'],
  ['이미 그 값', json({ success: true, data: { changed: false } }), 'success', '이미 그 값이에요.'],
  ['내용 없는 성공', json({ success: true }), 'success', '저장했어요. 다음 차례부터 적용돼요.'],
  ['칸이 틀림', json({ success: false, error: '고를 수 없는 값이에요.', data: { fields: ['count', 'cap'] } }, 400), 'danger', '고를 수 없는 값이에요.'],
  ['칸 이름이 없는 거절', json({ success: false, error: '틀려요.', data: { fields: 'count' } }, 400), 'danger', '틀려요.'],
  ['내용 없는 거절', json({ success: false }, 400), 'danger', '저장하지 못했어요(400).'],
  ['권한 없음', json({ success: false, error: '관리자만 할 수 있어요.', data: { fields: ['count'] } }, 403), 'danger', '관리자만 할 수 있어요.'],
  ['다른 사람이 먼저 저장함', json({ success: false, error: '다른 사람이 먼저 바꿨어요.' }, 409), 'warning', '다른 사람이 먼저 바꿨어요.'],
  ['200 인데 실패', json({ success: false }), 'danger', '저장하지 못했어요(200).'],
  ['500 인데 성공이라고 적힘', json({ success: true, data: {} }, 500), 'danger', '저장하지 못했어요(500).'],
  ['서버 오류 화면', page(502), 'danger', '응답을 읽지 못했어요(502).'],
  ['빈 답', json(null), 'danger', '응답을 읽지 못했어요(200).'],
  ['글자만 온 답', json('ok'), 'danger', '응답을 읽지 못했어요(200).'],
  ['끊김', cut, 'danger', '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.'],
];

it.each(ANSWERS)('설정을 저장했는데 %s: 같은 글이 보인다', async (_name, answer, kind, text) => {
  expect(messageIn(await bothDid([submit('settings')], { answer }))).toEqual([kind, text]);
});

it.each(ANSWERS)('스위치를 바꿨는데 %s: 같은 글이 보인다', async (_name, answer, kind, text) => {
  expect(messageIn(await bothDid([click('stop')], { answer }))).toEqual([kind, text]);
});

it('설정은 칸 종류에 맞는 값으로, 잠긴 칸은 빼고 보낸다', async () => {
  const sent = (await bothDid([submit('settings')])).find((one) => (one as unknown[])[0] === '보냄') as [string, string, RequestInit];
  expect(sent[1]).toBe('/settings');
  expect(JSON.parse(String(sent[2].body))).toEqual({
    values: { on: true, off: false, pages: 2, model: 'a', cap: '1.50', no_cap: null, count: 3, half: '1.5', blank: ' ', word: '셋' },
    expected_version: 4,
  });
});

it('다른 사람이 먼저 저장했을 때 새로 불러오기를 취소하면 입력한 값이 남는다', async () => {
  const conflict = json({ success: false, error: '다른 사람이 먼저 바꿨어요.' }, 409);
  expect(names(await bothDid([submit('settings')], { answer: conflict }))).toContain('다시 읽기');
  expect(names(await bothDid([submit('settings')], { answer: conflict, confirms: [false] }))).not.toContain('다시 읽기');
});

it('보내는 동안 또 눌러도 한 번만 보낸다', async () => {
  const seen = await bothDid([click('stop'), click('learn'), submit('settings')]);
  expect(names(seen).filter((name) => name === '보냄')).toHaveLength(1);
});

it('다른 양식은 건드리지 않는다', async () => {
  expect(names(await bothDid([submit('other')]))).not.toContain('보냄');
});

it.each(['settings', 'other'])('%s 양식을 보낼 때 브라우저가 스스로 보내는 것을 막는지가 같다', async (id) => {
  const stopped: boolean[] = [];
  const send: Act = () => {
    const event = new Event('submit', { bubbles: true, cancelable: true });
    document.getElementById(id)!.dispatchEvent(event);
    stopped.push(event.defaultPrevented);
  };
  await bothDid([send]);
  expect(stopped).toEqual([id === 'settings', id === 'settings']);
});

it.each<[string, Scene, unknown[]]>([
  ['주소에 적힌 탭을 연다', { hash: '#cs-tab-brain' }, ['탭']],
  ['없는 탭이면 그대로 둔다', { hash: '#cs-tab-none' }, []],
  ['탭 도구가 없으면 그대로 둔다', { hash: '#cs-tab-brain', noTabs: true }, []],
  ['남긴 저장 성공 글을 한 번 보인다', { flash: '저장했어요.' }, ['보이게 굴림']],
  ['탭을 열고 나서 글을 보인다', { hash: '#cs-tab-brain', flash: '저장했어요.' }, ['탭', '보이게 굴림']],
  ['저장소를 못 쓰면 글 없이 띄운다', { noStorage: true }, []],
])('띄울 때 %s', async (_name, scene, expected) => {
  const seen = await bothDid([], scene);
  expect(names(seen).slice(0, -3)).toEqual(expected);
  expect(seen[seen.length - 1]).toEqual(['남긴 글', null]);
});

it.each<Scene>([{ noStorage: true }, { noBox: true }])('저장소나 글 자리가 없어도 저장하고 다시 읽는다 %o', async (scene) => {
  expect(names(await bothDid([click('stop')], scene))).toContain('다시 읽기');
});

it.each(['tab', 'tab-empty'])('%s 탭을 열면 주소 끝이 같게 바뀐다', async (id) => {
  expect(names(await bothDid([showTab(id)])).includes('주소')).toBe(id === 'tab');
});

it('이 화면이 없는 문서에서는 아무 일도 하지 않는다', async () => {
  expect(names(await bothDid([], { flash: '저장했어요.' }, '<main></main>'))).toEqual(['띄운 뒤', '끝', '남긴 글']);
});

it.each([['옛', runOld], ['새', runNew]])('%s 스크립트가 두 번 실려도 한 번 누르면 한 번만 보낸다', async (_name, run) => {
  const twice = async (): Promise<void> => { await run(); await run(); };
  expect(names(await play(twice, [click('stop')], {})).filter((name) => name === '보냄')).toHaveLength(1);
});
