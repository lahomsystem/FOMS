/** 승인 대기 바탕 — 셈 · 글 · 본 시간 · 되돌리기 줄. */
import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { gateText, confirmText, scrub, titleOf } from '../../../frontend/knowledge/inbox/plain';
import { make } from '../../../frontend/knowledge/inbox/clock';
import { block } from '../../../frontend/knowledge/inbox/merge';
import type { InboxCard, InboxChange, Merge } from '../../../frontend/knowledge/inbox/types';
import {
  addressFor, BINS, binRows, bulkScope, DIFF_MAX, emptyLine, find, fromQuery, inBin, minutes, outsideDraft, phoneSplit,
  pcSummary, secsOf, setEst, stripTotals, textDiff, whenText,
} from '../../../frontend/knowledge/inbox/view';
import type { Display } from '../../../frontend/knowledge/lib/types';
import * as review from '../../../frontend/knowledge/shell/review-view';

const DISPLAY: Display = {
  types: { lesson: { label: '배운 점', color: '#111', icon: 'a' }, question: { label: '물어볼 것', color: '#222', icon: 'b' } },
  links: { applies_to: { label: '적용', color: '#333', out: '적용 대상', in: '적용되는 규칙' } },
};

function change(n: number, more: Partial<InboxChange> = {}): InboxChange {
  return {
    id: n * 10, op: 'update', grade: 'A', ai: false, action: null, fields: [{ field: 'name', before: '옛 이름', after: '새 이름' }],
    base: { changed: false, current: 1 }, gates: [], phone_ok: true, bulk_ok: true, link: null, ...more,
  } as InboxChange;
}

function card(n: number, bin: string, more: Partial<InboxChange> = {}): InboxCard {
  return { id: `c${n}`, type: 'lesson', key: `key-${n}`, name: `key-${n}`, title: `지식 ${n}`, exists: true, bin, main: change(n, more) } as unknown as InboxCard;
}

function many(bins: Record<string, number>): InboxCard[] {
  let n = 0;
  return Object.entries(bins).flatMap(([bin, count]) => Array.from({ length: count }, () => card(++n, bin)));
}

describe('바깥 글이 맞아요 칸', () => {
  const now = '합성 선반 깊이는 350mm 입니다. 합성 받침은 한 줄입니다.';
  const head = '승인된 규칙과 다름';

  it('바깥 글이 품으면 그대로, 어긋난 문장만 빼고, 못 찾으면 둘 다 둔다', () => {
    const clash = ['어긋남 — 회사 지식 「받침은 한 줄」 ↔ 직원 「받침은 두 줄」', head, '합성 받침은 두 줄입니다.'].join('\n');
    const lost = ['어긋남 — 회사 지식 「없는 구절」 ↔ 직원 「두 줄」', head, '합성 받침은 두 줄입니다.'].join('\n');
    expect(outsideDraft([head, now + ' 합성 손잡이는 없습니다.'].join('\n'), now)).toEqual({ text: now + ' 합성 손잡이는 없습니다.', mixed: false });
    expect(outsideDraft(clash, now)).toEqual({ text: '합성 선반 깊이는 350mm 입니다. 합성 받침은 두 줄입니다.', mixed: false });
    expect(outsideDraft(lost, now)).toEqual({ text: now + ' 합성 받침은 두 줄입니다.', mixed: true });
    expect(outsideDraft('', now)).toEqual({ text: now, mixed: false });
  });

  it('바깥 글이 이미 담은 문장은 두 번 넣지 않는다', () => {
    const base = '합성 깊이를 너무 줄이면 흔들립니다. 합성 깊이를 줄여도 값은 같습니다. 합성 시공은 세워서 합니다.';
    const outside = '합성 깊이를 크게 줄이면 소폭 추가됩니다. 합성 깊이를 너무 줄이면 흔들립니다. 합성 시공은 세워서 합니다.';
    const said = ['어긋남 — 회사 지식 「줄여도 값은 같습니다」 ↔ 직원 「소폭 추가」', head, outside].join('\n');
    expect(outsideDraft(said, base)).toEqual({ text: outside, mixed: false });
  });
});

describe('바뀌는 곳 견주기', () => {
  const NOW = '합성 선반 깊이는 350mm 입니다.';
  const parts = (before: string, after: string): string[][] => textDiff(before, after).map((p) => [p.kind, p.text]);

  it('바뀌는 곳만 짚는다', () => {
    expect(parts(NOW, NOW)).toEqual([['same', NOW]]);
    expect(parts(NOW, NOW + '\n합성 벽 붙임은 두 줄이에요.')).toEqual([['same', NOW], ['add', '\n합성 벽 붙임은 두 줄이에요.']]);
    expect(parts('합성 상판은 한 장입니다. 합성 받침은 한 줄입니다. 합성 문짝은 둘입니다.',
      '합성 상판은 한 장입니다. 합성 받침은 두 줄로 놓습니다. 합성 문짝은 둘입니다.')).toEqual(
      [['same', '합성 상판은 한 장입니다. 합성 받침은 '], ['del', '한 줄입니다.'], ['add', '두 줄로 놓습니다.'], ['same', ' 합성 문짝은 둘입니다.']]);
    expect(parts('가나 다라 마바', '사아 자차 카타')).toEqual([['del', '가나 다라 마바'], ['add', '사아 자차 카타']]);
    expect([parts('', '새 글'), parts('옛 글', ''), parts('', '')]).toEqual([[['add', '새 글']], [['del', '옛 글']], []]);
  });

  it('자리를 옮긴 문장은 한 번만 보인다', () => {
    const head = '합성 선반 깊이는 350mm 입니다. 합성 ';
    expect(parts(head + '받침은 한 줄로 넣습니다. 합성 손잡이는 푸쉬가 기본입니다.',
      head + '손잡이는 푸쉬가 기본입니다. 합성 받침은 두 줄로 넣어 드립니다.')).toEqual(
      [['same', head], ['del', '받침은 한 줄로 넣습니다. 합성 '], ['same', '손잡이는 푸쉬가 기본입니다.'], ['add', ' 합성 받침은 두 줄로 넣어 드립니다.']]);
  });

  it('한도를 넘으면 통째로 바꾸되 앞뒤 같은 곳은 남긴다', () => {
    const words = Array.from({ length: DIFF_MAX + 50 }, (_, i) => `합성${i}`);
    const many1 = words.join(' ');
    const flipped = [...words].reverse().join(' ');
    expect(parts(many1, flipped)).toEqual([['del', many1], ['add', flipped]]);
    expect(parts(many1, many1 + '\n덧붙인 줄')).toEqual([['same', many1], ['add', '\n덧붙인 줄']]);
    const at = many1.indexOf('합성300 ');
    expect(parts(many1, many1.replace('합성300 ', '합성삼백 '))).toEqual(
      [['same', many1.slice(0, at)], ['del', '합성300'], ['add', '합성삼백'], ['same', many1.slice(at + '합성300'.length)]]);
  });

  it('빈칸과 줄바꿈을 잃지 않는다', () => {
    const pairs: [string, string][] = [
      [NOW, NOW + ' 합성 손잡이는 없습니다.'], ['  앞 빈칸\n\n두 줄 띄움  ', '앞 빈칸\n한 줄 띄움 끝\t'], ['첫 줄\r\n둘째 줄\n', '첫 줄\n둘째 줄\r\n셋째 줄'],
      ['가 나 다 라 마', '마 라 다 나 가'], ['같은 말 같은 말 같은 말', '같은 말 다른 말 같은 말 같은 말'], ['', '  \n'], ['\n', ''],
    ];
    for (const [before, after] of pairs) {
      const got = textDiff(before, after);
      expect(got.filter((p) => p.kind !== 'del').map((p) => p.text).join('')).toBe(after);
      expect(got.filter((p) => p.kind !== 'add').map((p) => p.text).join('')).toBe(before);
      expect(got.every((p, i) => p.text && (!i || got[i - 1]!.kind !== p.kind))).toBe(true);
    }
  });
});

describe('묶음 셈과 글', () => {
  it('숫자 띠는 줄을 더한 값과 같다', () => {
    const cards = many({ content: 4, decide: 1, rules: 2 });
    expect(stripTotals(cards, 7)).toEqual({ today: 14, minutes: 6, knowledge: 7, actions: 7 });
    expect(stripTotals(cards, undefined)).toEqual({ today: 7, minutes: 4, knowledge: 7, actions: 0 });
    expect(stripTotals([], 0)).toEqual({ today: 0, minutes: 0, knowledge: 0, actions: 0 });
    expect(stripTotals(null, '3')).toEqual({ today: 3, minutes: 1, knowledge: 0, actions: 3 });
    expect([minutes(0, 25), minutes(1, 5), minutes(4, 25)]).toEqual([0, 1, 2]);
  });

  it('묶음 줄 · 첫 장 미리 보기 · 빈 묶음 글', () => {
    const cards = [...many({ content: 2, decide: 1, rules: 1 }), { ...card(9, 'zzz'), title: '모르는 묶음' }];
    cards[2]!.main.op = 'create';
    cards[2]!.type = 'question';
    cards[3]!.main.link = { kind: 'applies_to', from: 'a', to: 'b', from_label: '상판 규격', to_label: '상판 재단' };
    const rows = binRows(cards, DISPLAY);
    expect(rows.map((r) => [r.key, r.title, r.n, r.mins])).toEqual([
      ['content', '② 새 지식과 수정된 지식', 3, 1], ['decide', '③ 사장님 결정이 필요한 항목', 1, 1], ['rules', '⑥ 지식 연결', 1, 1]]);
    expect(rows[0]!.line).toBe('새로 등록되거나 수정되는 지식입니다. 내용이 맞는지 확인해 주세요.');
    expect(rows.map((r) => r.peek)).toEqual(['배운 점: 지식 1', '물어볼 것: 지식 3 (새 지식)', '상판 규격의 적용 대상: 상판 재단']);
    expect(emptyLine(cards)).toBe('① 다른 이름 등록, ④ 같은 내용이 적힌 곳 연결, ⑤ 견적 계산기 제품과 옵션에는 지금 처리할 항목이 없습니다.');
    expect(emptyLine([])).toBe('');
    expect(emptyLine(many({ names: 1, content: 1, decide: 1, mark: 1, calc: 1, rules: 1 }))).toBe('');
  });

  it('옆 메뉴의 짧은 이름이 묶음과 같다', () => {
    const side = readFileSync('templates/brain/ds/partials/inbox_side.html', 'utf8');
    const part = side.slice(side.indexOf('bin_nav'), side.indexOf('start_bin'));
    const pairs = [...part.matchAll(/\('(\w+)', '([^']+)'\)/g)].map((m) => [m[1], m[2]]);
    expect(pairs).toEqual(BINS.map((b) => [b.key, b.short]));
  });

  it('주소가 연 묶음을 지닌다', () => {
    const searches = ['?tab=inbox&bin=names', '?bin=later', '?tab=inbox&bin=zzz', '?tab=inbox&bin=content2', '', null];
    expect(searches.map((s) => fromQuery(s))).toEqual(['names', 'later', '', '', '', '']);
    expect([addressFor('/brain', '', ''), addressFor('/brain', 'mark', '')]).toEqual(['/brain?tab=inbox', '/brain?tab=inbox&bin=mark']);
  });

  it('폰에서 못 정하는 카드는 PC 칸으로 요약한다', () => {
    const cards = [card(1, 'content'), card(2, 'content', { phone_ok: false }), card(3, 'content', { base: { changed: true, current: 2 } }),
      card(4, 'decide', { phone_ok: false }), card(5, 'content'), card(6, 'mark', { phone_ok: false, link: { kind: 'copy_in', from: 'a', to: 'b' } })];
    const split = phoneSplit(cards, { c5: true }, review);
    expect(split.phone.map((c) => c.id)).toEqual(['c1', 'c4']);
    expect(split.pc.map((c) => c.id)).toEqual(['c2', 'c3', 'c5', 'c6']);
    expect(pcSummary(split.pc, DISPLAY)).toBe('배운 점 3건, 연결 1건');
  });

  it('한꺼번에 승인은 연 묶음을 따른다', () => {
    const cards = [card(1, 'content'), card(2, 'content'), card(3, 'content', { base: { changed: true, current: 2 } }),
      card(4, 'content', { bulk_ok: false }), card(5, 'names'), card(6, 'decide'), card(7, 'rules')];
    const scope = (bin: string, wide: string[], deferred: Record<string, unknown> = {}): number[] => bulkScope(cards, bin, wide, deferred, review);
    expect([scope('', ['names']), scope('', [], { c2: true }), scope('content', ['names']), scope('names', ['names']), scope('decide', []),
      scope('later', [])]).toEqual([[10, 20], [10, 50], [10, 20], [], [], []]);
  });

  it('때 글은 오늘이면 시각, 아니면 날짜', () => {
    expect([whenText('2026-11-08 10:00', '2026-11-08'), whenText('2026-11-08 10:00', '2026-11-09'), whenText('', 'x')]).toEqual(['10:00', '11-08', '']);
  });

  it('⑥ 은 서버 차례 그대로이고 잰 어림 초를 쓴다', () => {
    const cards = [card(3, 'rules'), card(1, 'rules'), card(2, 'rules')];
    expect(inBin(cards, 'rules').map((c) => c.id)).toEqual(['c3', 'c1', 'c2']);
    const rules = find('rules')!;
    const before = secsOf(rules);
    setEst({ rules: 12 });
    const measured = secsOf(rules);
    setEst(null);
    expect([before, measured, secsOf(rules)]).toEqual([25, 12, 25]);
  });
});

describe('쉬운 말', () => {
  it('기록용 번호와 영어 키를 걷는다', () => {
    expect(scrub('이름표 · 결정 번호 채움')).toBe('이름표와 결정 번호를 채웁니다');
    expect(scrub('새 용어 항목')).toBe('새로 정리한 용어입니다');
    expect(scrub('결정 번호를 확인했습니다: D8')).not.toContain('D8');
    const got = scrub('기준 단계가 다르다 (D84 ③) 와 (새 4)');
    expect(got).not.toContain('D84');
    expect(got).not.toContain('새 4');
    expect(got).toContain('다릅니다');
    expect([scrub('price-discretion 값'), scrub('some-unknown-key 값')]).toEqual(['가격 재량 값', '값']);
  });

  it('만든 사람 말을 쉬운 말로 바꾼다', () => {
    expect(scrub('예약 기준 답이 정본 값(예약금 · 계좌)을 글로 박았다.')).toBe('예약 기준 답이 기준 값(예약금 · 계좌)을 글에 그대로 적어 두었습니다.');
    const got = scrub('무몰딩 천고 한도를 네 항목이 글로 되풀이한다 — 새 규격 항목 하나를 정본으로 두고 가리킨다.');
    expect(got).toContain('한 곳에만 적고 나머지는 그곳을 가리키게 합니다');
    expect(got).not.toContain('정본');
    expect(scrub('승인 항목(새 5).')).not.toContain('(새 5)');
  });

  it('걸린 검사 · 확인 칸 · 제목 글', () => {
    const gate = gateText({ label: '숫자 출처', text: '실패' });
    expect(gate).toContain('어디서 왔는지');
    expect(gate).not.toContain('실패');
    const josa = (_w: string, k: string): string => (k === 'i' ? '이' : '으로');
    expect(confirmText('설치 가능 요일', '월~토', false, josa)).toBe("'설치 가능 요일'이 '월~토'으로 바뀝니다. 확인했습니다");
    expect(confirmText('글', 'x', true, josa)).toContain('바뀜을 확인');
    expect([titleOf({ title: 'price-discretion' }), titleOf({ title: '설치 가능 요일' })]).toEqual(['가격 재량', '설치 가능 요일']);
  });
});

describe('본 시간 재기', () => {
  let t = 0;
  const clock = () => { t = 0; return make(() => t); };

  it('창이 앞에 있고 보일 때만 센다', () => {
    const c = clock();
    c.see('7', 400); t = 1000;
    c.wake(false); t = 3000;
    c.wake(true); t = 3500;
    c.see('7', 0); t = 9000;
    expect([c.ms('7'), c.ms('8')]).toEqual([1500, 0]);
  });

  it('한 번에 한 장만 센다', () => {
    const c = clock();
    c.see('a', 300); t = 1000;
    c.see('b', 500); t = 3000;
    c.forget('b'); t = 3500;
    expect([c.ms('a'), c.ms('b')]).toEqual([1500, 2000]);
  });

  it('똑같이 보이면 손이 간 카드를 센다', () => {
    const c = clock();
    c.see('216', 193); c.see('308', 193); t = 1000;
    c.point('308'); t = 5000;
    c.see('308', 0); t = 6000;
    expect([c.ms('216'), c.ms('308')]).toEqual([2000, 4000]);
  });

  it('똑같이 보이면 세던 카드를 그대로 센다', () => {
    const c = clock();
    c.see('9', 200); t = 1000;
    c.see('3', 200); t = 3000;
    c.point('3'); c.forget('3'); t = 4000;
    expect([c.ms('9'), c.ms('3')]).toEqual([4000, 0]);
  });
});

interface FakeSeen {
  target: Element;
  isIntersecting: boolean;
  intersectionRatio: number;
  intersectionRect: { height: number };
}

/** 지켜보는 눈 둘을 가짜로 끼우고 시계를 새로 연다. */
async function screenClock() {
  vi.resetModules();
  const log: string[] = [];
  const fire = { seen: (_: FakeSeen[]): void => undefined, size: (_: { target: Element }[]): void => undefined };
  let t = 0;
  vi.stubGlobal('IntersectionObserver', class {
    constructor(cb: (e: FakeSeen[]) => void) { fire.seen = cb; }
    observe(): void { log.push('see'); }
    unobserve(): void { log.push('drop'); }
  });
  vi.stubGlobal('ResizeObserver', class {
    constructor(cb: (e: { target: Element }[]) => void) { fire.size = cb; }
    observe(): void { /* 가짜 */ }
    unobserve(): void { /* 가짜 */ }
  });
  vi.spyOn(window.performance, 'now').mockImplementation(() => t);
  Object.defineProperty(window, 'innerHeight', { value: 800, configurable: true });
  const k = await import('../../../frontend/knowledge/inbox/clock');
  k.startClock();
  return { k, log, fire, at: (next: number) => { t = next; } };
}

describe('화면에 붙인 시계', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

  it('카드 키가 바뀌면 다시 잰다', async () => {
    const { k, log, fire } = await screenClock();
    const node = document.createElement('div');
    k.watch(node, 308);
    log.length = 0;
    fire.size([{ target: node }]);
    fire.size([{ target: document.createElement('div') }]);
    expect(log).toEqual(['drop', 'see']);
  });

  it('다시 그려도 같은 제안 번호는 이어 센다', async () => {
    const { k, fire, at } = await screenClock();
    const node = () => document.createElement('div');
    const see = (target: Element, ratio: number, height: number) =>
      fire.seen([{ target, isIntersecting: ratio > 0, intersectionRatio: ratio, intersectionRect: { height } }]);
    const first = node(); k.watch(first, 7); see(first, 0.8, 300); at(1000);
    const again = node(); k.watch(again, 7);
    see(first, 0, 0);
    see(again, 0.8, 300); at(1500);
    const small = node(); k.watch(small, 8); see(small, 0.3, 100); at(2000);
    const tall = node(); k.watch(tall, 9); see(tall, 0.4, 420); at(2600);
    expect([k.ms(7), k.ms(8), k.ms(9)]).toEqual([2000, 0, 600]);
    k.done(9); at(3000);
    expect(k.ms(7)).toBe(2400);
  });
});

describe('합치기 카드의 줄', () => {
  const merge = (more: Partial<Merge>): Partial<InboxChange> => ({
    sentence: '직원이 알게 될 글',
    merge: { keep_text: '합성 남길 글', retire: [], moves: [], drops: [], stays: [], overflow: 0, ...more } as Merge,
  });
  const lines = (node: HTMLElement | null, tag: string): string[] =>
    [...node!.children].filter((c) => c.tagName === tag).map((c) => c.textContent || '');

  it('남길 내용 · 사용 중지 · 연결 줄을 그리고 빈 목록은 뺀다', () => {
    const full = block(merge({
      retire: [{ title: '합성 옛 높이', text: '합성 옛 글' }, { title: '합성 낱말', text: '' }], moves: ['합성 남길 → 합성 문짝 (적용)'],
      drops: ['합성 옛 → 합성 미닫이 (적용)'], stays: ['합성 넓은 → 합성 옛 (위 항목)'], overflow: 2,
    }));
    expect(lines(full, 'SPAN')).toEqual(['남길 내용', '사용 중지할 지식', '남길 지식으로 옮길 연결', '남길 지식에 이미 있어서 해제할 연결',
      '옮기지 못해 사용이 끝난 지식에 그대로 두는 연결']);
    expect(lines(full, 'P')).toEqual(['합성 남길 글', '합성 옛 높이: 합성 옛 글', '합성 낱말: (내용 없음)', '합성 남길 → 합성 문짝 (적용)',
      '합성 옛 → 합성 미닫이 (적용)', '합성 넓은 → 합성 옛 (위 항목)', '다른 이름 2개는 등록할 수 있는 개수를 넘어 등록하지 못했습니다.']);
    expect([...block(merge({}))!.children].map((c) => [c.tagName, c.textContent])).toEqual([['SPAN', '남길 내용'], ['P', '합성 남길 글']]);
    expect(block({ sentence: '직원이 알게 될 글' })).toBeNull();
  });
});

/** 되돌리기 줄이 있는 화면과 새 되돌리기 모듈. */
async function undoScreen(message: string) {
  vi.resetModules();
  window.sessionStorage.clear();
  document.body.innerHTML = '<div data-ds-inbox data-proposals-url="/api/brain/proposals"><p data-ds-inbox-status></p>'
    + '<div data-ds-inbox-undo hidden><span data-ds-inbox-undo-text></span><button data-ds-inbox-undo-do>되돌리기</button></div></div>';
  const posts: [string, unknown][] = [];
  vi.stubGlobal('fetch', async (url: string, init: { body: string }) => {
    posts.push([url, JSON.parse(init.body)]);
    return { ok: true, status: 200, json: async () => ({ success: true, data: { message } }) };
  });
  const reload = vi.fn(async () => undefined);
  const undo = await import('../../../frontend/knowledge/inbox/undo');
  undo.startUndo(reload);
  const line = document.querySelector<HTMLElement>('[data-ds-inbox-undo]')!;
  const button = line.querySelector('button')!;
  const press = async (): Promise<void> => { button.click(); await new Promise((r) => setTimeout(r, 0)); };
  return { undo, line, button, posts, reload, press };
}

describe('방금 정한 것 되돌리기', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('합치기 카드는 합치기 되돌리기를 부른다', async () => {
    const screen = await undoScreen('');
    screen.undo.offer({ id: 10, title: '지식 1', merge: true });
    expect([screen.line.hidden, screen.button.textContent, screen.line.querySelector('span')!.textContent])
      .toEqual([false, '합치기 되돌리기', "방금 처리한 항목 '지식 1'"]);
    await screen.press();
    expect(screen.posts.map((p) => p[0])).toEqual(['/api/brain/proposals/10/merge-undo']);
    expect(screen.reload).toHaveBeenCalledTimes(1);
  });

  it('묶음 승인은 묶음 번호로 되돌리고 줄을 치운다', async () => {
    const screen = await undoScreen('3건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요.');
    screen.undo.offer({ id: 5, title: '합성 슬라이딩장', group: 'g-test' });
    expect(screen.button.textContent).toBe('묶음 되돌리기');
    await screen.press();
    expect(screen.posts).toEqual([['/api/brain/proposals/group/undo', { group: 'g-test' }]]);
    expect(screen.line.hidden).toBe(true);
    expect(document.querySelector('[data-ds-inbox-status]')!.textContent).toBe('3건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요.');
  });
});
