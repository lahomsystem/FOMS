/** 도면 전달 창의 비교 칸. 어느 도면을 바꾸는지와 어느 제품인지를 고르고, 고른 것이 보내는 값이 되는지 본다. */
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { attach, links, picked, sheetTargets, targets } from '../../../frontend/drawing_base/compare/outcome';
import { check, latestPlan, sendPlan, startCompare } from '../../../frontend/drawing_base/compare/panel';
import { need, press, textOf, textsOf } from '../support/screen';

const ITEMS = [{ ref: 'r1', name: '붙박이장' }, { ref: 'r2', name: '신발장' }, { ref: 'r3', name: '거실장', day: '1/6(수)' }];
const OLDS = [
  { key: 'k/1.jpg', filename: '하나.jpg' }, { key: 'k/2.jpg', filename: '둘.jpg', sheet_id: 's2' }, { key: 'k/3.pdf', filename: '셋.pdf' },
];
const LINK = { items: ITEMS, files: { 'k/1.jpg': ['r1'], 'k/2.jpg': ['r2'] }, sheets: { s2: ['r2'], s9: ['r3'] } };
const SEE = '아직 확인하지 않은 도면이 있습니다. 두 도면을 견줘 봐 주세요.';
const WHICH = '어느 제품 도면인지 골라 주세요.';

interface Page {
  mode?: string;
  olds?: unknown[];
  link?: object | null;
  /** 전달 대기 시트. 모두 골라져 있다. */
  sheets?: string[];
  status?: string;
}

/** 미리 보기의 답. */
let plan: object | null = null;
let asked: string[] = [];

const file = (name: string, size = 1): File => new File(['x'.repeat(size)], name, { lastModified: 5 });
const modal = (): HTMLElement => need(document, '#dwTransferModal');
const mode = (): string => need<HTMLSelectElement>(document, '#dw-transfer-mode').value;
const change = (selector: string): boolean => need(document, selector).dispatchEvent(new Event('change', { bubbles: true }));
const tags = (): string[] => textsOf(document, '.dc-list .dc-tag');
const message = (): string => textOf(document, '[data-dc-msg]');
const to = (key: string): void => { void press(document, `[data-dc="to"][data-value="${key}"]`); };
const item = (ref: string): void => { void press(document, `[data-dc="item"][data-value="${ref}"]`); };
const row = (at: number): void => { void press(document, `[data-dc="at"][data-value="${at}"]`); };
const see = (): void => { void press(document, '[data-dc="see"]'); };
const after = (): string[] => textsOf(document, '.dc-after li');
const choice = (key: string): HTMLButtonElement => need<HTMLButtonElement>(document, `[data-dc="to"][data-value="${key}"]`);

function setMode(value: string): void {
  need<HTMLSelectElement>(document, '#dw-transfer-mode').value = value;
  change('#dw-transfer-mode');
}

function upload(...files: File[]): void {
  Object.defineProperty(need(document, '#dw-transfer-files'), 'files', { value: files, configurable: true });
  change('#dw-transfer-files');
}

/** 미리 보기를 부를 때까지 기다리고, 온 답을 화면에 앉힌다. */
async function served(): Promise<void> {
  await vi.advanceTimersByTimeAsync(200);
}

function open({ mode: first = '', olds = OLDS, link = LINK, sheets = [], status = 'CONFIRMED' }: Page = {}): void {
  const cards = sheets.map((id) => `<label class="dw-pending-card" data-sheet-id="${id}" data-key="p/${id}"><img src="/raw/${id}" alt="시트 ${id}">
    <input type="checkbox" class="dw-pending-checkbox" value="${id}" checked></label>`);
  document.body.innerHTML = `<script type="application/json" id="erp-drawing-workbench-config">${JSON.stringify({ order_id: 7, drawing_status: status, drawing_files: olds, item_link: link })}</script>
    <div id="dwTransferModal">${cards.join('')}<input type="file" id="dw-transfer-files" multiple>
    <select id="dw-transfer-mode"><option value=""></option>${['APPEND', 'REPLACE', 'REPLACE_ALL', 'KEEP'].map((name) => `<option>${name}</option>`).join('')}</select>
    <div data-dc-root hidden></div><span data-dc-msg></span></div>`;
  modal().dispatchEvent(new Event('show.bs.modal', { bubbles: true }));
  vi.advanceTimersByTime(0);
  setMode(first);
}

startCompare();

beforeEach(() => {
  plan = null;
  asked = [];
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
  let count = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${count += 1}`);
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
  Element.prototype.scrollIntoView = () => undefined;
  vi.stubGlobal('fetch', async (url: string) => {
    asked.push(decodeURIComponent(url.split('?')[1] ?? ''));
    return new Response(JSON.stringify({ success: true, data: { plan } }), { headers: { 'Content-Type': 'application/json' } });
  });
  onTestFinished(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
});

describe('바꿀 도면', () => {
  it('보내는 도면이 없으면 칸을 감춘다', () => {
    open({ mode: 'REPLACE' });
    expect(need(document, '[data-dc-root]').hidden).toBe(true);
    upload(file('새.jpg'));
    expect(need(document, '[data-dc-root]').hidden).toBe(false);
    setMode('KEEP');
    expect(need(document, '[data-dc-root]').hidden).toBe(true);
    expect([picked(), targets(), check()]).toEqual([[], [], true]);
  });

  it('교체는 저절로 정하지 않고, 고르면 두 도면을 나란히 보인다', () => {
    open({ mode: 'REPLACE' });
    upload(file('새.jpg'));
    expect(picked()).toEqual(['']);
    expect(textOf(document, '.dc-view.is-empty')).toBe('바꿀 도면을 아래에서 골라 주세요.');
    expect(check()).toBe(false);
    expect(message()).toBe(SEE);
    to('k/2.jpg');
    expect(message()).toBe('');
    expect(textsOf(document, '.dc-pic figcaption')).toEqual(['지금 도면2번 · 신발장', '새 도면새.jpg']);
    expect(Array.from(document.querySelectorAll<HTMLImageElement>('.dc-view img'), (one) => one.getAttribute('src'))).toEqual(['/api/files/view/k/2.jpg', 'blob:1']);
    expect([picked(), targets(), check()]).toEqual([['k/2.jpg'], ['k/2.jpg'], true]);
    expect(after()).toEqual(['그대로 1번 · 붙박이장', '바뀜 2번 · 신발장', '그대로 3번 · 셋.pdf']);
  });

  it('지금 도면과 새 도면이 한 장씩이면 저절로 짝짓는다', () => {
    open({ mode: 'REPLACE', olds: OLDS.slice(0, 1) });
    upload(file('새.jpg'));
    expect([picked(), check()]).toEqual([['k/1.jpg'], true]);
  });

  it('도면을 고르면 비어 있거나 추가이던 전달 모드가 따라 바뀌고, 다른 줄은 그대로다', () => {
    open();
    upload(file('가.jpg'));
    to('k/1.jpg');
    expect(mode()).toBe('REPLACE');
    open();
    upload(file('가.jpg'));
    to('NEW');
    expect(mode()).toBe('APPEND');
    open({ mode: 'APPEND', link: null });
    upload(file('가.jpg'), file('나.jpg'));
    row(1);
    to('k/1.jpg');
    expect([mode(), picked()]).toEqual(['REPLACE', ['NEW', 'k/1.jpg']]);
  });

  it('전달 모드를 직접 바꾸면 자리를 처음부터 다시 정한다', () => {
    open({ mode: 'REPLACE', link: null });
    upload(file('가.jpg'));
    to('k/2.jpg');
    setMode('APPEND');
    expect(picked()).toEqual(['NEW']);
  });

  it('다른 파일이 가져간 도면은 누를 수 없다', () => {
    open({ mode: 'REPLACE', link: null });
    upload(file('가.jpg'), file('나.jpg'));
    to('k/1.jpg');
    row(1);
    expect(choice('k/1.jpg').disabled).toBe(true);
    expect(choice('k/1.jpg').textContent).toContain('다른 파일이 바꿉니다');
    expect(tags()).toEqual(['확인함', '확인 전']);
  });

  it('파일을 빼도 나머지 파일이 고른 것은 그대로고, 같은 파일 두 장은 따로 고른다', () => {
    open({ mode: 'REPLACE', link: null });
    const [first, second] = [file('같음.jpg'), file('같음.jpg')];
    upload(first, second, file('셋.jpg'));
    to('k/1.jpg');
    row(2);
    to('k/3.pdf');
    expect(picked()).toEqual(['k/1.jpg', '', 'k/3.pdf']);
    upload(first, file('셋.jpg'));
    expect(picked()).toEqual(['k/1.jpg', 'k/3.pdf']);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:2');
  });

  it('빼는 단추를 누르면 그 단추가 먼저 사라져도 남은 파일을 보인다', () => {
    open({ mode: 'REPLACE', link: null });
    const second = file('나.jpg');
    upload(file('가.jpg'), second);
    modal().insertAdjacentHTML('beforeend', '<div id="dw-transfer-preview"><button data-file-index="0"><i></i></button></div>');
    const button = need(document, '#dw-transfer-preview button');
    button.addEventListener('click', () => {
      Object.defineProperty(need(document, '#dw-transfer-files'), 'files', { value: [second], configurable: true });
      button.remove();
    });
    void press(document, '#dw-transfer-preview i');
    vi.advanceTimersByTime(0);
    expect(textsOf(document, '.dc-pic figcaption')[1]).toBe('새 도면나.jpg');
  });

  it('뺐다가 다시 넣은 파일이 그사이 다른 파일이 가져간 도면을 함께 바꾸지 않는다', () => {
    open({ mode: 'REPLACE', link: null });
    const [first, second] = [file('가.jpg'), file('나.jpg')];
    upload(first);
    to('k/1.jpg');
    upload(second);
    to('k/1.jpg');
    upload(first, second);
    expect([picked(), check()]).toEqual([['', 'k/1.jpg'], false]);
  });

  it('창을 다시 열면 고른 것을 잊는다', () => {
    open({ mode: 'REPLACE', link: null });
    upload(file('가.jpg'));
    to('k/1.jpg');
    modal().dispatchEvent(new Event('show.bs.modal', { bubbles: true }));
    expect(picked()).toEqual(['']);
  });

  it('그림이 아닌 도면은 이름과 여는 단추를 보인다', () => {
    open({ mode: 'REPLACE' });
    upload(file('새.pdf'));
    to('k/3.pdf');
    expect(textsOf(document, '.dc-view.is-file span')).toEqual(['3번 · 셋.pdf', '새.pdf']);
    expect(document.querySelector('[data-dc="zoom"]')).toBeNull();
  });

  it('한쪽만 그림이면 단추에 보이는 것만 적고, 나머지를 보는 길을 알린다', () => {
    open({ mode: 'REPLACE', link: null });
    upload(file('새.pdf'));
    to('k/1.jpg');
    expect([textOf(document, '.dc-under [data-dc="zoom"]'), textOf(document, '.dc-only')]).toEqual(['지금 도면 화면 가득 보기', '새 도면은 그림 파일이 아니라서 [열어 보기]로 봐 주세요.']);
    upload(file('새.jpg'));
    to('k/3.pdf');
    expect([textOf(document, '.dc-under [data-dc="zoom"]'), textOf(document, '.dc-only')]).toEqual(['새 도면 화면 가득 보기', '지금 도면은 그림 파일이 아니라서 [열어 보기]로 봐 주세요.']);
    to('k/1.jpg');
    expect([textOf(document, '.dc-under [data-dc="zoom"]'), document.querySelector('.dc-only')]).toEqual(['화면 가득 견줘 보기', null]);
  });

  it('파일을 고르면 견줄 자리로 내려 주고, 전달 모드만 바꾸면 그대로 둔다', () => {
    open({ mode: 'REPLACE' });
    const moved = vi.spyOn(Element.prototype, 'scrollIntoView');
    upload(file('새.jpg'));
    expect(moved.mock.contexts).toEqual([need(document, '[data-dc-root]')]);
    setMode('APPEND');
    upload();
    expect(moved).toHaveBeenCalledTimes(1);
  });

  it('작은 그림이 아직 없으면 원본을 대신 보인다', () => {
    open({ mode: 'REPLACE' });
    upload(file('새.jpg'));
    const image = need<HTMLImageElement>(document, '.dc-old img');
    expect(image.getAttribute('src')).toBe('/api/files/thumb/k/1.jpg?w=640');
    image.dispatchEvent(new Event('error'));
    expect(image.getAttribute('src')).toBe('/api/files/view/k/1.jpg');
  });
});

describe('전체 교체', () => {
  const three = (): void => upload(file('홍길동1.jpg'), file('홍길동3.jpg'), file('홍길동2.jpg'));

  it('파일 이름의 번호로 추천하고, 한 장씩 확인해야 보낼 수 있다', () => {
    open({ mode: 'REPLACE_ALL', link: null });
    three();
    expect([picked(), tags(), check()]).toEqual([['k/1.jpg', 'k/3.pdf', 'k/2.jpg'], ['확인 전', '확인 전', '확인 전'], false]);
    expect(document.querySelector('.dc-after')).toBeNull();
    expect(textOf(document, '[data-dc="see"]')).toBe('맞아요, 다음 도면');
    see();
    see();
    expect(textOf(document, '[data-dc="see"]')).toBe('맞아요');
    see();
    expect([tags(), check()]).toEqual([['확인함', '확인함', '확인함'], true]);
    expect(after()).toEqual(['바뀜 1번 · 하나.jpg', '바뀜 2번 · 둘.jpg', '바뀜 3번 · 셋.pdf']);
  });

  it('추천이 틀려 다른 도면을 고르면, 그 도면을 추천받았던 줄은 다시 골라야 한다', () => {
    open({ mode: 'REPLACE_ALL', link: null });
    three();
    row(1);
    to('k/2.jpg');
    expect(picked()).toEqual(['k/1.jpg', 'k/2.jpg', '']);
    expect(tags()).toEqual(['확인 전', '확인함', '확인 전']);
  });

  it('파일마다 이어받는 도면을 적어 보낸다', () => {
    open({ mode: 'REPLACE_ALL', link: null });
    const files = [file('새것.jpg'), file('3.jpg')];
    upload(...files);
    to('NEW');
    expect(attach([{ key: 'u/a' }, { key: 'u/b' }], files)).toEqual([{ key: 'u/a', replace_of: 'NEW' }, { key: 'u/b', replace_of: 'k/3.pdf' }]);
  });

  it('모자라면 빠지는 도면을 크게 알리고, 빠지는 도면도 고를 수 있다', async () => {
    plan = { changed: { removed: [1, 2, 3] } };
    open({ mode: 'REPLACE_ALL' });
    upload(file('1.jpg'));
    await served();
    expect(choice('k/2.jpg').disabled).toBe(false);
    see();
    expect(textOf(document, '.dc-gone')).toBe('2번 · 신발장, 3번 · 셋.pdf 도면이 빠집니다. 계속 쓰는 도면이면 파일을 더 올리거나 전달 모드를 교체로 바꿔 주세요.');
  });
});

describe('전달 대기 시트', () => {
  it('같은 시트의 옛 도면이 있으면 그 자리로 가고, 아니면 고른다', () => {
    open({ mode: 'REPLACE', sheets: ['s2', 's9'] });
    expect(textOf(document, '.dc-olds, .dc-pair + .dc-under + .dc-h')).toBe('같은 마법사 시트의 새 도면이라 이 자리에서 바뀝니다.');
    row(1);
    to('k/1.jpg');
    expect(targets()).toEqual(['k/2.jpg', 'k/1.jpg']);
    expect([picked(), sheetTargets()]).toEqual([[], { s9: 'k/1.jpg' }]);
    expect(sendPlan()).toEqual({ sheets: ['s2', 's9'], sheetPicks: ['s9:k/1.jpg'], picks: [], mode: 'REPLACE', retransfer: true });
  });

  it('시트가 바꾸고 한 장만 남아도 파일을 저절로 짝짓지 않는다', () => {
    open({ mode: 'REPLACE', sheets: ['s2'], olds: OLDS.slice(0, 2) });
    upload(file('새.jpg'));
    expect([picked(), check()]).toEqual([[''], false]);
  });

  it('올린 파일이 시트의 자리를 고르면 그 시트를 이번 전달에서 뺀다', () => {
    open({ mode: 'REPLACE', sheets: ['s2'] });
    upload(file('새.jpg'));
    row(1);
    expect(choice('k/2.jpg').textContent).toContain('누르면 그 도면을 빼고 이 파일로 바꿉니다');
    to('k/2.jpg');
    expect(need<HTMLInputElement>(document, '.dw-pending-checkbox').checked).toBe(false);
    expect([picked(), sheetTargets(), targets()]).toEqual([['k/2.jpg'], undefined, ['k/2.jpg']]);
  });
});

describe('제품', () => {
  it('바꾸는 도면의 제품을 이어받고, 모르면 묻는다', () => {
    open({ mode: 'REPLACE' });
    const files = [file('새.jpg')];
    upload(...files);
    to('k/1.jpg');
    expect(textOf(document, '.dc-item')).toBe('제품: 붙박이장 (바꾸는 도면과 같음)');
    expect(links([{ key: 'u/1' }], files)).toEqual({ 'u/1': ['r1'] });
    to('k/3.pdf');
    expect(textOf(document, '.dc-item')).toBe('어느 제품 도면인가요?');
    expect(check()).toBe(false);
    expect(message()).toBe(WHICH);
    item('r2');
    item('r3');
    item('r2');
    expect(textsOf(document, '[data-dc="item"].is-on')).toEqual(['거실장 시공 1/6(수)']);
    expect([links([{ key: 'u/1' }], files), check()]).toEqual([{ 'u/1': ['r3'] }, true]);
  });

  it('마법사 시트가 아는 제품은 묻지 않고, 시트 번호로 함께 보낸다', () => {
    open({ mode: 'APPEND', sheets: ['s9'] });
    expect(textOf(document, '.dc-item')).toBe('제품: 거실장');
    expect([links([], []), check()]).toEqual([{ s9: ['r3'] }, true]);
  });

  it.each([['제품을 모르는 주문', null], ['제품이 하나인 주문', { items: ITEMS.slice(0, 1), files: {} }]])('%s 은 묻지 않는다', (_, link) => {
    open({ mode: 'APPEND', link });
    upload(file('새.jpg'));
    expect([document.querySelector('.dc-item'), links([{ key: 'u/1' }], [file('새.jpg')]), check()]).toEqual([null, undefined, true]);
  });

  it('추가인데 같은 제품 도면이 있으면 알리고, 누르면 교체로 바꾼다', () => {
    open({ mode: 'APPEND' });
    upload(file('새.jpg'));
    expect(document.querySelector('.dc-warn')).toBeNull();
    item('r2');
    expect(textOf(document, '.dc-warn')).toBe('신발장 도면이 이미 있습니다. 이대로 보내면 두 장이 모두 남습니다.2번 도면과 교체하기');
    void press(document, '.dc-warn button');
    expect([mode(), picked(), document.querySelector('.dc-warn')]).toEqual(['REPLACE', ['k/2.jpg'], null]);
  });

  it('올리지 못한 파일이 빠졌으면 이름으로 짝을 찾고, 모르면 멈춘다', () => {
    open({ mode: 'REPLACE' });
    const files = [file('가.jpg'), file('못 올림.jpg'), file('같음.jpg'), file('같음.jpg', 2)];
    upload(...files);
    to('k/1.jpg');
    row(2);
    to('k/2.jpg');
    const created = [{ key: 'u/1', filename: '가.jpg' }];
    expect(attach(created, files).map(({ replace_of: pick }) => pick)).toEqual(['k/1.jpg']);
    expect(links(created, files)).toEqual({ 'u/1': ['r1'] });
    ['모르는 이름', '같음.jpg'].forEach((filename) => {
      expect(() => attach([{ key: 'u/9', filename }], files)).toThrow('올리지 못한 도면이 있습니다');
    });
  });
});

describe('미리 보기', () => {
  it('확인하지 않은 도면이 남았으면 셈한 결과를 내놓지 않는다', async () => {
    plan = { changed_line: '바뀐 도면: 도면 1 (고침)' };
    open({ mode: 'REPLACE_ALL', link: null });
    upload(file('홍길동1.jpg'), file('홍길동2.jpg'));
    await served();
    see();
    await served();
    expect(latestPlan()).toBeNull();
    see();
    await served();
    expect(latestPlan()).toEqual(plan);
  });

  it('이어서 고르면 한 번만 묻고, 저절로 빠지는 도면은 고르면 그 자리를 이어받는다', async () => {
    plan = { changed: { removed: [1] } };
    open({ mode: 'REPLACE', link: null, status: 'RETURNED' });
    upload(file('가.jpg'));
    to('k/2.jpg');
    await served();
    expect(asked).toEqual(['pick=k/2.jpg&mode=REPLACE&retransfer=1']);
    expect(choice('k/1.jpg').textContent).toContain('보내면 빠집니다');
    expect(after()[0]).toBe('빠짐 1번 · 하나.jpg');
    to('k/1.jpg');
    expect([picked(), after()[0]]).toEqual([['k/1.jpg'], '바뀜 1번 · 하나.jpg']);
  });

  it('다 골랐는데 서버가 안 된다고 하면 그 까닭을 바로 보인다', async () => {
    plan = { error: '바꿀 도면을 골라 주세요.' };
    open({ mode: 'REPLACE', link: null });
    upload(file('가.jpg'));
    await served();
    expect(message()).toBe('');
    to('k/2.jpg');
    await served();
    expect(message()).toBe('바꿀 도면을 골라 주세요.');
  });

  it('기다리는 사이 다시 고르면 늦게 온 답은 버린다', async () => {
    const waiting: (() => void)[] = [];
    vi.stubGlobal('fetch', () => new Promise((resolve) => {
      const at = waiting.length;
      waiting.push(() => resolve(new Response(JSON.stringify({ success: true, data: { plan: { changed: { removed: [at ? 1 : 3] } } } }), { headers: { 'Content-Type': 'application/json' } })));
    }));
    open({ mode: 'REPLACE', link: null });
    upload(file('가.jpg'));
    await served();
    to('k/2.jpg');
    await served();
    waiting[1]?.();
    await vi.advanceTimersByTimeAsync(0);
    waiting[0]?.();
    await vi.advanceTimersByTimeAsync(0);
    expect(['k/1.jpg', 'k/3.pdf'].map((one) => choice(one).textContent?.includes('보내면 빠집니다'))).toEqual([true, false]);
  });
});

describe('화면 가득 견줘 보기', () => {
  const titles = (): string[] => textsOf(document, '.dz-pane .dc-tag');
  const key = (name: string): KeyboardEvent => {
    const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });
    document.body.dispatchEvent(event);
    return event;
  };

  it('나란히 보고, 번갈아 보고, Escape 는 이 창만 닫는다', () => {
    open({ mode: 'REPLACE' });
    upload(file('새.jpg'));
    to('k/1.jpg');
    void press(document, '.dc-under [data-dc="zoom"]');
    expect(titles()).toEqual(['지금 도면 1번 · 붙박이장', '새 도면 · 새.jpg']);
    void press(document, '[data-dz="one"]');
    expect(titles()).toEqual(['새 도면 · 새.jpg']);
    key(' ');
    expect(titles()).toEqual(['지금 도면 1번 · 붙박이장']);
    const heard = vi.fn();
    modal().addEventListener('keydown', heard);
    document.addEventListener('keydown', heard);
    onTestFinished(() => document.removeEventListener('keydown', heard));
    expect(key('Escape').defaultPrevented).toBe(true);
    expect(document.querySelector('.dz')).toBeNull();
    expect(heard).not.toHaveBeenCalled();
  });

  it('두 그림이 같은 자리에서 함께 커지고, 처음 크기로 돌아온다', () => {
    open({ mode: 'REPLACE' });
    upload(file('새.jpg'));
    to('k/1.jpg');
    void press(document, '.dc-view');
    const sizes = (): string[] => Array.from(document.querySelectorAll<HTMLElement>('.dz-pane img'), ({ style }) => style.transform);
    void press(document, '[data-dz="bigger"]');
    expect(sizes()).toEqual(['translate(0px,0px) scale(1.4)', 'translate(0px,0px) scale(1.4)']);
    void press(document, '[data-dz="reset"]');
    expect(sizes()).toEqual(['translate(0px,0px) scale(1)', 'translate(0px,0px) scale(1)']);
    modal().dispatchEvent(new Event('hide.bs.modal', { bubbles: true }));
    expect(document.querySelector('.dz')).toBeNull();
  });

  it('새로 더하는 도면은 그 그림만 보인다', () => {
    open({ mode: 'APPEND', link: null });
    upload(file('새.jpg'));
    void press(document, '.dc-under [data-dc="zoom"]');
    expect(titles()).toEqual(['새 도면 · 새.jpg']);
    expect(document.querySelector('[data-dz="one"]')).toBeNull();
  });
});
