/** 화면 조각의 CSS 를 미리 받는 일이 옛 셸과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { put } from './head_old_and_new';
import { sameSwap, settle, type Desk } from './swap_old';

const PIECE = `<p>글</p><link rel="stylesheet" href="/a.css?v=1"><link href='/b.css' rel='preload stylesheet'>
  <LINK REL=StyleSheet HREF=c.css><link rel="stylesheet" href="/a.css?v=1"><link rel="stylesheet"><link href="/no-rel.css">
  <link rel="icon" href="/i.png"><link rel="stylesheet" href=""><link rel="stylesheet" href="http://["><link rel = "stylesheet"
  media="print" href = "https://cdn.example/d.css"/><link rel="" href="/e.css"><linkx rel="stylesheet" href="/f.css">`;

const linksInHead = (): string[] => Array.from(document.head.querySelectorAll('link'), (link) => link.outerHTML);

/** 가짜 문서는 받은 척하고 바로 load 를 알린다. 그 소식을 막고, 부를 때만 알리는 함수를 돌려준다. */
function holdLinks(): (kind: string) => void {
  const heard: [string, () => void][] = [];
  vi.spyOn(HTMLLinkElement.prototype, 'addEventListener').mockImplementation((kind: string, act: unknown) => { heard.push([kind, act as () => void]); });
  return (kind) => heard.filter(([name]) => name === kind).forEach(([, act]) => act());
}

function start({ shell, note }: Desk, html: string): void {
  void shell.preloadFragmentStylesheets(html).then((value: unknown) => note('끝', value === undefined || Array.isArray(value)));
}

test('head 에 없는 CSS 만 적힌 차례대로 넣고, 1.5초가 지나면 기다리지 않는다', async () => {
  const log = await sameSwap(async (desk) => {
    holdLinks();
    start(desk, PIECE);
    await settle();
    desk.note(linksInHead());
    await vi.advanceTimersByTimeAsync(1499);
    desk.note('아직');
    await vi.advanceTimersByTimeAsync(1);
    desk.note('1.5초');
  }, () => { document.head.innerHTML = '<link rel="stylesheet" href="/b.css"><link rel="preload" as="style" href="/a.css?v=1">'; });
  expect(log.map(([what]) => what)).toEqual([expect.any(Array), '아직', '끝', '1.5초']);
  expect(log[0]![0]).toHaveLength(5);
});

test.each(['load', 'error'])('모두 %s 되면 바로 넘어간다', async (kind) => {
  const log = await sameSwap(async (desk) => {
    const answer = holdLinks();
    start(desk, PIECE);
    await settle();
    desk.note('기다림');
    answer(kind);
    await settle();
    desk.note('바로');
  });
  expect(log.map(([what]) => what)).toEqual(['기다림', '끝', '바로']);
});

test.each(['', '<p>글</p>', '<LINK rel="stylesheet" href="/a.css">', '<link rel="icon" href="/a.css">'])('받을 것이 없으면 기다리지 않는다 — %s', async (html) => {
  await sameSwap(async (desk) => {
    start(desk, html);
    await settle();
    desk.note(linksInHead());
  });
});

test('미리 받은 조각의 CSS 는 받아만 두고, 같은 주소는 다시 살피지 않는다', async () => {
  const log = await sameSwap(({ shell, main, note }) => {
    main.innerHTML = '<link rel="StyleSheet" href="/b.css"><link rel="preload" as="STYLE" href="/c.css"><link rel="preload" as="font" href="/a.css?v=1">';
    shell.warmFragmentStylesheets(PIECE.replace('c.css', '/c.css'));
    note(linksInHead());
    document.head.innerHTML = '';
    main.innerHTML = '';
    shell.warmFragmentStylesheets(`${PIECE}<link rel="stylesheet" href="/new.css">`);
    note(linksInHead());
  });
  expect(log[0]![0]).toHaveLength(2);
});

test('데이터 절약을 켠 기기에서는 미리 받지 않는다', async () => {
  const log = await sameSwap(({ shell, note }) => {
    let saving = true;
    put(navigator, 'connection', () => ({ saveData: saving }));
    shell.warmFragmentStylesheets(PIECE);
    note(linksInHead());
    saving = false;
    shell.warmFragmentStylesheets(PIECE);
    note(linksInHead().length);
  });
  expect(log[0]).toEqual([[]]);
});
