import { afterEach, describe, expect, it, vi } from 'vitest';
import { click, one, only, same, sameEntry, sent, settle, swap, trace } from './d3c-both';

afterEach(() => { vi.restoreAllMocks(); });

const APPROVE = '/api/orders/7/quest/approve';
const config = `<div id="erp-dashboard-config" data-team-labels='{"SALES":"영업팀"}' data-stage-labels='{"DRAWING":"도면"}'></div>`;
const screen = (button: string): string => `<div class="erp-dashboard">${config}${button}</div>`;
const TEAM = screen('<button class="erp-btn-approve-team" data-order-id="7" data-team="SALES"><i></i></button>');
const ASSIGNEE = screen('<button class="erp-btn-approve-assignee" data-order-id="7"><i></i></button>');
const approve = (html: string, answer: unknown, before?: () => Record<string, unknown>, yes = true) =>
  same(html, () => { click('i'); }, { server: { [APPROVE]: answer }, yes, ...(before && { before }) });
const lockedOf = (end: { cells: unknown[][] }): unknown => end.cells[0]?.[3];

describe('할 일 승인', () => {
  it('팀 승인은 팀을, 담당자 승인은 빈 몸을 보내고 받아 둔 화면을 버린 뒤 다시 연다', async () => {
    const shell = () => ({ FOMS_ERP_SHELL: { invalidatePrimaryNavFragmentCache: () => trace.push(['버림']) } });
    for (const [html, body] of [[TEAM, { team: 'SALES' }], [ASSIGNEE, {}]] as const) {
      const end = await approve(html, { success: true, all_approved: true }, shell);
      expect(sent(end)).toEqual([[APPROVE, body]]);
      expect(end.trace.slice(1)).toEqual([['버림'], ['알림', '기록했습니다'], ['새로고침']]);
    }
  });

  it('무엇이 됐는지 서버 답대로 알린다', async () => {
    const cases: [object, string[], string[]][] = [
      [{ completion_blocked: { message: '보류 중' }, all_approved: true }, ['보류 중'], ['보류 중']],
      [{ auto_transitioned: true, next_stage: 'DRAWING' }, ['도면 단계로 넘겼습니다'], ['도면 단계로 넘겼습니다']],
      [{ retransitioned: true, next_stage: 'NEW' }, ['NEW 단계로 넘겼습니다'], ['NEW 단계로 넘겼습니다']],
      [{ next_stage: 'DRAWING', missing_teams: ['SALES', 'CS'] }, ['기록했습니다 — 남은 팀: 영업팀, CS'], []],
      [{ auto_transitioned: true, missing_teams: [] }, ['기록했습니다 — 남은 팀: '], []],
    ];
    for (const [answer, team, assignee] of cases) {
      expect(only(await approve(TEAM, { success: true, ...answer }), '알림')).toEqual(team);
      expect(only(await approve(ASSIGNEE, { success: true, ...answer }), '알림')).toEqual(assignee);
    }
    const flash = await approve(TEAM, { success: true, all_approved: true }, () => ({ fomsFlashToast: (text: string) => trace.push(['띠', text]) }));
    expect([only(flash, '띠'), only(flash, '알림')]).toEqual([['기록했습니다'], []]);
  });

  it('남은 팀이 오지 않으면 팀 승인만 잘못됐다고 알린다', async () => {
    const team = await approve(TEAM, { success: true });
    expect([only(team, '알림'), only(team, '새로고침').length, lockedOf(team)]).toEqual([['처리 중 오류가 발생했습니다.'], 0, false]);
    expect(only(await approve(ASSIGNEE, { success: true }), '새로고침')).toHaveLength(1);
  });

  it('먼저 묻고, 그만두거나 이미 눌렀으면 보내지 않는다', async () => {
    const asks = TEAM.replace('<button', '<button data-confirm="넘길까요?"');
    expect(only(await approve(asks, { success: true, all_approved: true }), '물음')).toEqual(['넘길까요?']);
    const stop = await approve(asks, {}, undefined, false);
    expect([sent(stop), lockedOf(stop)]).toEqual([[], false]);
    const twice = await same(ASSIGNEE, () => { click('i'); click('i'); }, { server: { [APPROVE]: { success: true } } });
    expect([sent(twice).length, lockedOf(twice)]).toEqual([1, true]);
  });

  it('막히면 까닭을 알리고 단추를 푼다', async () => {
    const cases: [unknown, string][] = [
      [{ success: false, message: '도면 먼저', error: 'x', code: 'DRAWING_STATUS' }, '처리하지 못했습니다: 도면 먼저 (DRAWING_STATUS)'],
      [{ error: '없는 주문' }, '처리하지 못했습니다: 없는 주문'],
      [{}, '처리하지 못했습니다: 알 수 없는 오류'],
      [new Error('끊김'), '처리 중 오류가 발생했습니다.'],
      [new Response('null'), '처리 중 오류가 발생했습니다.'],
    ];
    for (const [given, said] of cases) {
      const end = await approve(ASSIGNEE, given);
      expect([only(end, '알림'), lockedOf(end), only(end, '새로고침').length]).toEqual([[said], false, 0]);
    }
  });

  it('관리자가 까닭을 적으면 한 번 더 보내고 그 답으로 알린다', async () => {
    const admin = (again: unknown) => () => ({ FomsAdminOverride: { retry: (request: unknown) => { trace.push(['다시', request]); return Promise.resolve(again); } } });
    const refused = { success: false, error: '막힘', code: 'HOLD_ACTIVE' };
    const end = await approve(TEAM, refused, admin({ ok: true, data: { success: true, all_approved: true } }));
    expect(only(end, '다시')).toEqual([{ url: APPROVE, method: 'POST', headers: { 'Content-Type': 'application/json' }, body: { team: 'SALES' }, code: 'HOLD_ACTIVE', message: '막힘' }]);
    expect([only(end, '알림'), only(end, '새로고침').length]).toEqual([['기록했습니다'], 1]);
    for (const again of [null, { ok: false, data: { success: true } }, { ok: true, data: null }, { ok: true, data: { success: false, message: '또 막힘' } }]) {
      expect(only(await approve(ASSIGNEE, refused, admin(again)), '알림')).toEqual(['처리하지 못했습니다: 막힘 (HOLD_ACTIVE)']);
    }
    expect(only(await approve(ASSIGNEE, refused, () => ({ FomsAdminOverride: {} })), '알림')).toHaveLength(1);
  });
});

describe('상세 안의 다른 단추', () => {
  it('첨부 단추는 첨부를 열되 생산과 시공 화면에서는 비킨다', async () => {
    const files = (around = ''): string => `${screen('<b class="erp-btn-attachments-preview" data-order-id="7"><i></i></b>')}${around}`;
    const open = (around?: string) => same(files(around), () => { click('i'); });
    expect(only(await open(), '요청')).toHaveLength(1);
    for (const name of ['erp-dashboard-production', 'erp-construction-dashboard']) expect((await open(`<div class="${name}"></div>`)).trace).toEqual([]);
  });

  it('도면 카드를 누르면 풀어 읽은 이름의 도면을 고르고 다른 단추는 보지 않는다', async () => {
    const cards = screen(`<select id="drawing-revision-target-key"><option value="">-</option><option value="a b">1</option></select><select id="drawing-sketch-target-key"><option value="a b">1</option></select>
      <div class="drawing-target-card" data-role="revision" data-key="a%20b"><button class="erp-btn-approve-assignee" data-order-id="7"><i></i></button></div>
      <div class="drawing-target-card" data-role="revision"><b></b></div>`);
    const end = await same(cards, () => {
      click('i');
      trace.push(['고른 도면', one<HTMLSelectElement>('#drawing-revision-target-key').value]);
      click('b');
      trace.push(['고른 도면', one<HTMLSelectElement>('#drawing-revision-target-key').value]);
    });
    expect([only(end, '고른 도면'), sent(end)]).toEqual([['a b', ''], []]);
  });
});

describe('대시보드에 들어올 때 스크립트 싣기', () => {
  const holder = (urls: string): string => `<div class="erp-dashboard"></div><p id="foms-chain-erp-dashboard-entry" data-urls="${urls}"></p>`;
  const added = (): HTMLScriptElement[] => trace.filter((step): step is HTMLScriptElement => step instanceof HTMLScriptElement);
  const names = ({ trace: all }: { trace: unknown[] }) => all.filter((step) => step instanceof HTMLScriptElement).map((step) => [step.getAttribute('src'), step.async]);
  const catching = () => {
    // 문서에 넣으면 정말 받으러 가므로 문서 밖의 상자에 담는다.
    const box = document.createElement('div');
    Object.assign(window, { scriptBox: box });
    vi.spyOn(document.head, 'appendChild').mockImplementation((node) => { trace.push(node); return box.appendChild(node); });
    return {};
  };
  const done = (): unknown => Reflect.get(window, '__fomsErpDashboardBundleLoaded');
  const waiting = (): unknown => Reflect.get(window, '__fomsErpDashboardBundlePromise');

  it('한꺼번에 차례대로 넣고 모두 끝나야 다 실은 것으로 친다', async () => {
    const html = holder(' /a.js?v=1  /b.js?v=1 ');
    const end = await sameEntry(html, async () => {
      swap(holder('/c.js'));
      const [a, b] = added();
      b?.onload?.(new Event('load'));
      await settle();
      trace.push(['끝', done()]);
      a?.onload?.(new Event('load'));
      await settle();
      trace.push(['끝', done(), waiting()]);
      swap(holder('/d.js'));
    }, { before: catching });
    expect(names(end)).toEqual([['/a.js?v=1', false], ['/b.js?v=1', false]]);
    expect(only(end, '끝')).toEqual([undefined, [true, null]]);
  });

  it('하나가 실패하면 다음에 그 파일만 새 주소로 다시 넣는다', async () => {
    const end = await sameEntry(holder('/a.js?v=1 /b.js?v=1'), async () => {
      const [a, b] = added();
      // 싣지 못한 것은 아무도 잡지 않는다. 시험이 그 때문에 멈추지 않게 여기서 잡는다.
      const failed = (waiting() as Promise<void>).catch((error: unknown) => { trace.push(['실패', String(error)]); });
      a?.onload?.(new Event('load'));
      (b?.onerror as () => void)();
      await failed;
      trace.push(['끝', done(), waiting()]);
      trace.push(['남은 것', (Reflect.get(window, 'scriptBox') as Element).children.length]);
      swap(holder('/a.js?v=2 /b.js?v=2'));
      added()[2]?.onload?.(new Event('load'));
      await settle();
      trace.push(['끝', done(), waiting()]);
    }, { before: catching });
    expect(names(end).map(([src]) => src)).toEqual(['/a.js?v=1', '/b.js?v=1', '/b.js?v=2']);
    expect(only(end, '남은 것')).toEqual([1]);
    expect(only(end, '실패')).toEqual(['Error: Failed to load /b.js?v=1']);
    expect(only(end, '끝')).toEqual([[undefined, null], [true, null]]);
    expect(only(end, '잘못')).toEqual(['[erp-dashboard-entry]']);
  });

  it('대시보드가 없으면 기다리고, 목록이 없으면 알린 뒤 다음 화면에서 또 찾는다', async () => {
    const end = await sameEntry('<p></p>', () => {
      swap('<div class="erp-dashboard"></div>');
      swap(holder('  '));
      swap(holder('/a.js'));
    }, { before: catching });
    expect(only(end, '잘못')).toHaveLength(2);
    expect(names(end)).toEqual([['/a.js', false]]);
    expect(only(await sameEntry(holder(''), () => undefined), '잘못')).toHaveLength(1);
    const early = await sameEntry(holder('/a.js'), () => {
      trace.push(['아직', added().length]);
      document.dispatchEvent(new Event('DOMContentLoaded'));
    }, { before: catching, early: true });
    expect([only(early, '아직'), names(early).length]).toEqual([[0], 1]);
  });
});
