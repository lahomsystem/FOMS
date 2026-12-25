/** 수정하기 화면의 '왜 고쳤나요' 칸. 이유와 사진이 보낸 뒤에 저장되는 차례와, 안 됐을 때 남는 것을 옛 스크립트와 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { cut, json, page } from '../support/server';
import type { Act, Answer, Scene, Step } from './send_play';
import { bothDid, byId, click, happened, leave, notice, screenHtml, sentTo, type } from './send_play';

const HTML = screenHtml({ detail: true });
const SENT = json({ success: true, data: { code: 'sent', message: '보냈어요.' } });
const SAVED = json({ success: true, data: { message: '저장했어요.' } });
const photo = (seq: number): Answer => json({ success: true, data: { seq } });
const REFUSED = json({ success: false, error: '오류 글', data: { message: '못 받아요.' } }, 409);
const STATUS = '[data-cs-detail-status]';

const picture = (name = '100x50.jpg', kind = 'image/jpeg', size = 10): File => new File(['x'.repeat(size)], name, { type: kind });
const event = (name: string, more: object): Event => Object.assign(new Event(name, { bubbles: true, cancelable: true }), more);
const pick = (...files: File[]): Act => () => {
  Object.defineProperty(byId('file'), 'files', { value: files, configurable: true });
  byId('file').dispatchEvent(new Event('change'));
};
const press = (selector: string, nth = 0): Act => () => { document.querySelectorAll<HTMLElement>(selector)[nth]!.click(); };
const takeOut = (nth: number): Act => press('.cs-detail__photo button', nth);
const tick = (nth: number): Act => press('.cs-detail__photo input', nth);
const states = (): (string | null)[] => Array.from(document.querySelectorAll('.cs-detail__photo > span'), (one) => one.textContent);
const againShown = (): boolean => !byId('again').classList.contains('d-none');
const order = (steps: Step[]): unknown[] => happened(steps, '보냄').map((step) => step[1]);
const scene = (answers: Record<string, Answer[]> = {}, more: Partial<Scene> = {}): Scene => ({
  html: HTML, answers: { '/send': [SENT], '/detail': [SAVED], '/photos': [photo(1), photo(2)], ...answers }, ...more,
});
function held(answer: Answer): { reply: Answer; release: Act } {
  let open: () => void = () => undefined;
  return { reply: async () => { await new Promise<void>((resolve) => { open = resolve; }); return answer(); }, release: () => { open(); } };
}

afterEach(leave);

it('보내기 전에는 아무것도 저장하지 않고, 보낸 뒤 이유와 사진을 한 장씩 차례로 올린다', async () => {
  const steps = await bothDid([type('detail', '너무 길어서'), pick(picture(), picture('5x5-투명.png', 'image/png')), tick(1), click('go')], scene());
  expect(order(steps)).toEqual(['/send', '/detail', '/photos', '/photos']);
  expect(sentTo(steps, '/detail')[0]!.body).toBe('{"detail":"너무 길어서"}');
  expect(sentTo(steps, '/photos').map((one) => one.body)).toEqual([
    [['photo', ['image/jpeg', 100], 'photo.jpg'], ['no_personal', '0']],
    [['photo', ['image/png', 100], 'photo.png'], ['no_personal', '1']],
  ]);
  expect(states()).toEqual(['저장함', '저장함']);
  expect(notice(STATUS)).toEqual(['success', '저장했어요.']);
  expect(againShown()).toBe(false);
});

it('보내지 못하면 이유와 사진도 저장하지 않는다', async () => {
  const steps = await bothDid([type('detail', '이유'), pick(picture()), click('go')], scene({ '/send': [cut] }));
  expect(order(steps)).toEqual(['/send']);
});

it('보냈는지 모르다가 갔다고 확인되면 그때 저장한다', async () => {
  const checking = json({ success: false, data: { code: 'checking', message: '확인 중' } }, 202);
  const steps = await bothDid([type('detail', '이유'), click('go')], scene({ '/send': [checking], '/reconcile': [checking, SENT] }));
  expect(order(steps)).toEqual(['/send', '/reconcile', '/reconcile', '/detail']);
});

it('적은 이유도 사진도 없으면 보내기만 한다', async () => {
  expect(order(await bothDid([click('go')], scene()))).toEqual(['/send']);
});

it.each<[string, Answer, string]>([
  ['거절(409)', REFUSED, '못 받아요.'],
  ['까닭만 있는 거절', json({ success: false, error: '오류 글' }, 400), '오류 글'],
  ['서버 오류 화면', page(502), '응답을 읽지 못했어요.'],
  ['끊김', cut, '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.'],
])('이유와 사진이 덜 올라가면 다시 저장할 수 있다: %s', async (_name, bad, text) => {
  const answers = { '/detail': [bad, SAVED], '/photos': [bad, photo(2), photo(3)] };
  const acts = [type('detail', '이유'), pick(picture(), picture()), click('go')];
  await bothDid(acts, scene({ ...answers, '/detail': [bad], '/photos': [bad, photo(2), bad] }));
  expect(states()).toEqual(['실패(다시 저장)', '저장함']);
  expect(notice(STATUS)).toEqual(['warning', `사진 1장 실패(다시 저장) — ${text}`]);
  expect(againShown()).toBe(true);
  const steps = await bothDid([...acts, click('again')], scene(answers));
  expect(order(steps)).toEqual(['/send', '/detail', '/photos', '/photos', '/detail', '/photos']);
  expect(states()).toEqual(['저장함', '저장함']);
  expect(againShown()).toBe(false);
});

it('이유만 저장하지 못하면 그 까닭이 남는다', async () => {
  await bothDid([type('detail', '이유'), click('go')], scene({ '/detail': [json({ success: false }, 500)] }));
  expect(notice(STATUS)).toEqual(['warning', '이유를 저장하지 못했어요.']);
  expect(againShown()).toBe(true);
});

it('저장하는 동안 다시 저장을 거듭 눌러도 한 번만 저장한다', async () => {
  const slow = held(photo(1));
  const steps = await bothDid([type('detail', '이유'), pick(picture()), click('go'), click('again'), click('again'), slow.release, click('again')],
    scene({ '/photos': [slow.reply, photo(2)] }));
  expect(order(steps)).toEqual(['/send', '/detail', '/photos']);
});

it('보낸 뒤에 이유를 고치거나 사진을 더 넣을 수 있다', async () => {
  const steps = await bothDid([click('go'), type('detail', '늦게 적음'), click('again'), type('detail', '늦게 적음'), pick(picture())], scene());
  expect(order(steps)).toEqual(['/send', '/detail', '/photos']);
  expect(againShown()).toBe(false);
});

it('올리는 동안 넣은 사진과 지운 이유도 옛 화면과 똑같이 다룬다', async () => {
  const slow = held(photo(1));
  await bothDid([pick(picture()), click('go'), pick(picture()), slow.release, click('again'), type('detail', '가'), click('again'), type('detail', ''), click('again')],
    scene({ '/photos': [slow.reply, photo(2)] }));
});

it('올리기 전에 뺀 사진은 올리지 않고, 올린 사진은 서버에서도 지운다', async () => {
  const before = await bothDid([pick(picture(), picture()), takeOut(0), click('go')], scene());
  expect(order(before)).toEqual(['/send', '/photos']);
  expect(happened(before, '그림 주소를 놓음')).toEqual([['그림 주소를 놓음', 'blob:1']]);
  const removed = json({ success: true, data: { message: '지웠어요.' } });
  const after = await bothDid([pick(picture()), click('go'), takeOut(0)], scene({ '/photos/1': [removed] }));
  expect(sentTo(after, '/photos/1')[0]!.method).toBe('DELETE');
  expect([states(), notice(STATUS)]).toEqual([[], ['secondary', '지웠어요.']]);
});

it.each<[string, Answer, string]>([
  ['거절', REFUSED, '못 받아요.'], ['끊김', cut, '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.'],
  ['아무 말 없는 거절', json({ success: false }, 500), '사진을 지우지 못했어요.'],
])('서버에서 지우지 못한 사진은 화면에 남는다: %s', async (_name, answer, text) => {
  await bothDid([pick(picture()), click('go'), takeOut(0)], scene({ '/photos/1': [answer] }));
  expect([states(), notice(STATUS)]).toEqual([['저장함'], ['warning', text]]);
});

it.each<[string, File[], number, string]>([
  ['받지 않는 꼴', [picture('5x5.gif', 'image/gif')], 0, 'JPEG · PNG · WebP 사진만 돼요(HEIC · GIF · PDF 안 됨).'],
  ['빈 파일', [picture('5x5.jpg', 'image/jpeg', 0)], 0, '빈 파일이에요.'],
  ['너무 큰 원본', [picture('5x5.jpg', 'image/jpeg', 15 * 1024 * 1024 + 1)], 0, '원본이 15MB 를 넘어요.'],
  ['줄여도 큰 사진', [picture('8x8.jpg')], 0, '줄여도 5MB 를 넘어요.'],
  ['깨진 사진', [picture('깨짐.jpg')], 0, '사진을 열지 못했어요.'],
  ['만들지 못한 사진', [picture('7x7.jpg')], 0, '사진을 열지 못했어요.'],
  ['너무 많은 사진', [picture(), picture(), picture()], 2, '사진은 5장까지예요.'],
  ['하나만 나쁜 묶음', [picture('5x5.gif', 'image/gif'), picture()], 1, 'JPEG · PNG · WebP 사진만 돼요(HEIC · GIF · PDF 안 됨).'],
])('받을 수 없는 사진은 까닭을 알린다: %s', async (_name, files, kept, text) => {
  await bothDid([pick(...files)], scene());
  expect([states().length, notice(STATUS)]).toEqual([kept, ['warning', text]]);
});

it.each([false, true])('사진을 줄여서 다시 그린다(그림을 바로 읽는 함수가 없음: %s)', async (noBitmap) => {
  const steps = await bothDid([pick(picture('4000x1000.jpg'), picture('300x200-투명.webp', 'image/webp')), pick(picture('깨짐.jpg'))], scene({}, { noBitmap }));
  expect(happened(steps, '그림 줄이기')).toEqual([['그림 줄이기', 1920, 480, 'image/jpeg', 0.88], ['그림 줄이기', 300, 200, 'image/png', 0.88]]);
  expect(happened(steps, '그림 그리기')[0]).toEqual(['그림 그리기', true, 'high', 0, 0, 1920, 480]);
});

it('끌어다 놓으면 받고, 끄는 동안 자리를 밝힌다', async () => {
  let lit: boolean[] = [];
  const drag = (name: string, more: object = {}): Act => () => {
    const one = event(name, more);
    byId('drop').dispatchEvent(one);
    lit.push(byId('drop').classList.contains('is-over'), one.defaultPrevented);
  };
  await bothDid([() => { lit = []; }, drag('dragover'), drag('dragleave'), drag('dragover'), drag('drop', { dataTransfer: { files: [picture()] } }), drag('drop')], scene());
  expect(lit).toEqual([true, true, false, false, true, true, false, true, false, true]);
  expect(states()).toHaveLength(1);
});

it('붙여넣은 것 가운데 그림만 받고, 글은 글 칸에 맡긴다', async () => {
  let taken: boolean[] = [];
  const paste = (clipboardData: unknown): Act => () => {
    const one = event('paste', { clipboardData });
    document.dispatchEvent(one);
    taken.push(one.defaultPrevented);
  };
  const image = { kind: 'file', type: 'image/png', getAsFile: () => picture('5x5.png', 'image/png') };
  const words = { kind: 'string', type: 'text/plain', getAsFile: () => null };
  const close: Act = () => { taken = taken.slice(-4); byId('detail').closest('details')!.open = false; };
  await bothDid([paste({ items: [words, image, { ...image, getAsFile: () => null }] }), paste({ items: [words] }), paste({}), paste(null), close, paste({ items: [image] })], scene());
  expect(taken).toEqual([true, false, false, false, false]);
  expect(states()).toHaveLength(1);
});

it('접힌 칸을 펼치면 높이를 다시 잰다', async () => {
  const fold = (open: boolean): Act => () => {
    const box = byId('detail').closest('details')!;
    byId<HTMLTextAreaElement>('detail').value = '하나\n둘\n셋';
    box.open = open;
    box.dispatchEvent(new Event('toggle'));
  };
  await bothDid([fold(false)], scene());
  expect(byId('detail').style.height).toBe('22px');
  await bothDid([fold(false), fold(true)], scene());
  expect(byId('detail').style.height).toBe('62px');
});

it('사진 스위치가 꺼진 화면은 이유만 저장하고 붙여넣기를 받지 않는다', async () => {
  const paste: Act = () => document.dispatchEvent(event('paste', { clipboardData: { items: [{ kind: 'file', type: 'image/png', getAsFile: () => picture() }] } }));
  const steps = await bothDid([paste, type('detail', '이유'), click('go')], scene({}, { html: screenHtml({ detail: true, photos: false }) }));
  expect(order(steps)).toEqual(['/send', '/detail']);
});

it('사진 제한을 읽지 못하면 다섯 장까지 받는다', async () => {
  await bothDid([pick(...Array.from({ length: 6 }, () => picture()))], scene({}, { html: screenHtml({ detail: true, limits: '깨진 글' }) }));
  expect(states()).toHaveLength(5);
});

type Rule = (...words: unknown[]) => unknown;
let old: Record<string, Rule>;
let now: Record<string, Rule>;
beforeEach(async () => {
  document.body.innerHTML = '';
  ['send-screen', 'edit-detail'].forEach((name) => { new Function(readFileSync(`static/js/cs-agent/${name}.js`, 'utf8'))(); });
  const kept = window as unknown as Record<string, Record<string, Rule>>;
  old = { ...kept.FOMS_CS_SEND, ...kept.FOMS_CS_EDIT_DETAIL };
  vi.resetModules();
  const parts = await Promise.all([
    import('../../../frontend/assistant/send/screen'), import('../../../frontend/assistant/send/edit_save'), import('../../../frontend/assistant/send/edit_detail'),
  ]);
  now = Object.assign({}, ...parts) as unknown as Record<string, Rule>;
});

const kind = (type: unknown, size: unknown): object => ({ type, size });
it.each<[string, unknown[][]]>([
  ['fitSize', [[20, 2, 90], [88, 2, 90], [89, 2, 90], [300, 0, 0], [20, 2, NaN]]],
  ['admit', [[kind('image/jpeg', 1), 4, {}], [kind('image/jpeg', 1), 5, {}], [kind('IMAGE/PNG', 1), 1, { maxPhotos: 1 }], [kind('IMAGE/PNG', 1), 0, { maxPhotos: 1 }],
    [kind(null, 1), 0, {}], [kind('image/webp', 0), 0, {}], [kind('image/jpg', 15 * 1024 * 1024), 0, {}], [kind('image/jpg', 15 * 1024 * 1024 + 1), 0, {}]]],
  ['fitBox', [[4000, 1000, 1920], [1000, 4000, 0], [1920, 10, 1920], [1921, 1, 1920], [0, 0, 5], [10.4, 10.6, 100]]],
  ['outType', [[true], [false]]],
  ['photoBody', [[{ type: 'image/png', noPersonal: true }], [{ type: 'image/jpeg', noPersonal: false }]]],
])('셈하는 함수 %s 의 답이 옛것과 같다', (name, calls) => {
  expect(calls.map((words) => now[name]!(...words))).toEqual(calls.map((words) => old[name]!(...words)));
});
