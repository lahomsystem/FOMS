/** 저절로 저장하기가 옛 스크립트와 똑같은 때에 똑같은 글을 저장하는지 본다. */
import { describe, expect, it, vi } from 'vitest';
import { type Desk, KEY, el, hide, kept, press, same, saves, tell } from './e4a-both';

const ADD = { order: 0 };
const EDIT = { order: 31 };
const NAME = '#erp-customer-name';
const NOTES = '#erp-notes';
const RESUME = '#erp-restore-resume';
const DISCARD = '#erp-restore-discard';
const asking = () => el('#erp-restore-banner').style.display !== 'none';
const values = () => [asking(), el(NAME).value, el(NOTES).value];
const edited = (key = KEY.edit) => (kept(key) as { payload: { notes: string } } | null)?.payload.notes;

/** 끊긴 채 새 주문을 써서 이 기기에만 남긴다. */
async function writeOffline({ server, type, wait }: Desk, name = '홍길동') {
  server.online = false;
  type(NAME, name);
  await wait(3000);
}

/** 저장된 주문의 메모를 고쳐 작업본을 남긴다. */
async function editNotes({ type, wait }: Desk, notes: string) {
  type(NOTES, notes);
  await wait(700);
}

describe('새 주문을 저장하는 때', () => {
  it('손을 멈추고 0.7초 뒤 이 기기에, 2.5초 뒤 서버에 적는다', async () => {
    const { shots } = await same(ADD, async ({ type, wait, shot }) => {
      type(NAME, '홍길');
      await wait(600);
      type(NAME, '홍길동');
      for (const ms of [699, 1, 1799, 1]) { await wait(ms); shot(); }
    });
    expect(shots.slice(1, 5).map((one) => [KEY.add in one.kept, saves(one).length])).toEqual([[false, 0], [true, 0], [true, 0], [true, 1]]);
    expect(saves(shots[4]!)[0]).toMatchObject({ order_id: 0, draft_token: '표식-1-1' });
    expect(shots[4]!.order).toEqual([501, 2, '표식-1-1']);
  });

  it('같은 초안에 이어 적고, 첫 버전 번호를 그대로 둔다', async () => {
    const { last } = await same(ADD, async ({ type, wait }) => {
      for (const name of ['홍길동', '김철수', '김철수']) { type(NAME, name); await wait(2500); }
    });
    expect(saves(last).map((one) => one.order_id)).toEqual([0, 501]);
    expect(last.order.slice(0, 2)).toEqual([501, 2]);
  });

  it('칸을 떠나면 기다리지 않고 서버에 적는다', async () => {
    const { shots } = await same(ADD, async ({ type, wait, shot }) => {
      type(NAME, '홍길동');
      el(NAME).dispatchEvent(new Event('blur'));
      await wait(0);
      shot();
      await wait(3000);
    });
    expect(shots.map((one) => saves(one).length)).toEqual([0, 1, 1]);
  });

  it('빈 양식은 어디에도 적지 않고, 쓰던 것을 지우면 이 기기의 것도 지운다', async () => {
    const { shots } = await same(ADD, async ({ server, type, wait, shot, autosave }) => {
      type(NAME, ' ');
      await wait(3000);
      shot();
      server.online = false;
      for (const name of ['홍길동', '']) { type(NAME, name); await wait(700); shot(); }
      await autosave.saveServer();
    });
    expect(shots.slice(1).map((one) => [KEY.add in one.kept, saves(one).length])).toEqual([[false, 0], [true, 0], [false, 0], [false, 0]]);
  });

  it.each(['beforeunload', 'hidden'])('떠날 때(%s) 서버로 띄워 보낸다', async (how) => {
    const { last } = await same(ADD, ({ type }) => {
      type(NAME, '홍길동');
      if (how === 'hidden') hide('hidden');
      else tell(how, window);
    });
    expect(last.sent.slice(-1)[0]).toMatchObject(['띄워 보냄', '/api/orders/erp/draft/autosave', 'application/json', expect.stringContaining('"csrf_token":"csrf"')]);
    expect(KEY.add in last.kept).toBe(how === 'hidden');
  });

  it.each(['없음', '막힘'])('띄워 보내기가 %s 이면 떠나도 끊기지 않는 요청으로 보낸다', async (how) => {
    const { last } = await same(ADD, async ({ type, wait }) => {
      type(NAME, '홍길동');
      const value = how === '없음' ? undefined : () => { throw new Error('막힘'); };
      Object.defineProperty(navigator, 'sendBeacon', { configurable: true, value });
      tell('beforeunload', window);
      await wait(0);
    });
    expect(last.sent.slice(-1)[0]).toMatchObject(['/api/orders/erp/draft/autosave', { keepalive: true, credentials: 'same-origin' }]);
  });

  it('빈 양식이면 떠날 때 보내지 않는다', async () => {
    const { last } = await same(ADD, () => { tell('beforeunload', window); });
    expect(last.sent).toHaveLength(1);
  });

  it.each(['online', 'visible'])('못 보낸 글은 다시 이어지면(%s) 한 번 더 보낸다', async (how) => {
    const { shots } = await same(ADD, async (desk) => {
      const again = async () => {
        if (how === 'online') tell('online', window);
        else hide('visible');
        await desk.wait(0);
        desk.shot();
      };
      await writeOffline(desk);
      await again();
      desk.server.online = true;
      await again();
      await again();
    });
    expect(shots.slice(1, 4).map((one) => saves(one).length)).toEqual([2, 3, 3]);
  });

  it('서버가 거절해도 같은 글을 다시 보낼 수 있다', async () => {
    const { last } = await same(ADD, async (desk) => {
      desk.server.refuse = true;
      desk.type(NAME, '홍길동');
      await desk.wait(2500);
      desk.shot();
      desk.server.refuse = false;
      desk.type(NAME, '홍길동');
      await desk.wait(2500);
    });
    expect(saves(last)).toHaveLength(2);
    expect(last.dirty[0]).toBe(false);
  });

  it('앞 저장의 답이 늦어도 다음 글을 이어 보내고, 저장 약속은 둘 다 끝나야 끝난다', async () => {
    const { result } = await same(ADD, async ({ server, type, wait, autosave }) => {
      const done: string[] = [];
      server.slow = 1000;
      type(NAME, '홍길동');
      void autosave.saveServer().then(() => done.push('첫째'));
      await wait(400);
      server.slow = 0;
      type(NAME, '김철수');
      void autosave.saveServer().then(() => done.push('둘째'));
      void autosave.saveServer().then(() => done.push('같은 글'));
      await wait(500);
      const early = [...done];
      await wait(3000);
      return [early, done];
    });
    expect(result).toEqual([[], ['첫째', '둘째', '같은 글']]);
  });

  it('이어쓰던 초안이 치워졌으면 새 초안의 번호와 버전을 받는다', async () => {
    const { last } = await same(ADD, async ({ server, type, wait }) => {
      type(NAME, '홍길동');
      await wait(2500);
      server.draft = null;
      server.version = 40;
      type(NAME, '김철수');
      await wait(2500);
    });
    expect(last.order.slice(0, 2)).toEqual([502, 41]);
  });
});

describe('새 주문에 쓴 것이 있나', () => {
  it.each([
    ['#erp-notes', '메모', 1], ['#erp-customer-phone', '010-0000-0000', 1], ['#erp-customer-phone', '000-0000-0000', 0],
    [NAME, 'ERP Order', 0], ['#erp-address', '서울', 1], ['#erp-address', '-', 0], ['#erp-deposit-amount', '100,000', 1],
    ['#erp-discount-amount', '5000', 1], ['#erp-free-input-text', '덤', 1], ['#erp-cash-receipt', '번호', 1],
    ['#erp-balance-note', '나중에', 1], ['#erp-manager', '홍길동', 0], ['#erp-deposit-amount', '0', 0],
  ])('%s 에 %s 을 쓰면 서버 저장은 %i번', async (cell, value, times) => {
    const { last } = await same(ADD, async ({ type, wait }) => { type(cell, value); await wait(2500); });
    expect(saves(last)).toHaveLength(times);
  });

  it.each([['product_name', '붙박이장', 1], ['spec', '2400', 1], ['price', '1000', 1], ['color', '상담', 0]])('품목의 %s 칸', async (name, value, times) => {
    const { last } = await same(ADD, async ({ type, wait }) => {
      el('#erp-items').innerHTML = `<div class="erp-item-row"><input data-erp="${name}"></div>`;
      type(`[data-erp="${name}"]`, value);
      await wait(2500);
    });
    expect(saves(last)).toHaveLength(times);
  });

  it.each([['견적서 손줄', { manual_rows: [{ product_name: '선반' }] }, 1], ['빈 견적서 손줄', { manual_rows: [{ product_name: ' ' }] }, 0], ['줄 없음', {}, 0]])('%s', async (_, estimate_preview, times) => {
    const { last } = await same(ADD, async ({ type, wait }) => {
      Object.assign(window, { __erpLastStructuredData: { estimate_preview } });
      type('#erp-manager', '홍길동');
      await wait(2500);
    });
    expect(saves(last)).toHaveLength(times);
  });
});

describe('새 주문 이어쓰기', () => {
  /** 서버에 초안을 남기고 새로 고친다. */
  const leaveDraft = async ({ type, wait, reload }: Desk) => {
    type(NAME, '홍길동');
    await wait(2500);
    await reload(ADD);
  };

  it('서버 초안을 불러와 같은 초안에 이어 적는다', async () => {
    const { result, last } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      const before = values();
      desk.shot();
      press(RESUME);
      await desk.wait(500);
      desk.shot();
      desk.type(NOTES, '덧붙임');
      await desk.wait(2500);
      return [before, values()];
    });
    expect(result).toEqual([[true, '', ''], [false, '홍길동', '덧붙임']]);
    expect(saves(last).slice(-1)[0]!.order_id).toBe(501);
  });

  it('버리면 서버 초안을 지운다', async () => {
    const { last, result } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      press(DISCARD);
      await desk.wait(500);
      return asking();
    });
    expect(result).toBe(false);
    expect(last.server).toBeNull();
  });

  it('버릴지 물을 때 아니라고 하면 그대로 둔다', async () => {
    const { result } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      window.confirm = () => false;
      press(DISCARD);
      await desk.wait(500);
      return [asking(), !!desk.server.draft];
    });
    expect(result).toEqual([true, true]);
  });

  it('못 불러오면 안내를 다시 띄우고 쓰던 초안으로 돌아간다', async () => {
    const { result, last } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      desk.server.online = false;
      press(RESUME);
      await desk.wait(500);
      return [asking(), el('#erp-autosave-indicator').textContent];
    });
    expect(result).toEqual([true, '먼저 쓰던 내용을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.']);
    expect(last.order[0]).toBe(0);
  });

  it('안내를 둔 채 새로 쓴 글은 따로 두고, 먼저 쓰던 초안을 불러온다', async () => {
    const { result, last } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      desk.type(NAME, '김철수');
      await desk.wait(100);
      press(RESUME);
      await desk.wait(500);
      desk.shot();
      return [values(), el('#erp-autosave-indicator').textContent];
    });
    expect(result).toEqual([[false, expect.any(String), ''], expect.stringContaining('방금 쓴 내용은 다음에 열 때 다시 묻습니다')]);
    expect(saves(last).some((one) => one.structured_data.parties.customer.name === '김철수')).toBe(true);
  });

  it('불러오는 동안에는 저장하지 않는다', async () => {
    const { shots } = await same(ADD, async (desk) => {
      await leaveDraft(desk);
      desk.server.slow = 6000;
      press(RESUME);
      await desk.wait(100);
      desk.shot();
      desk.type(NOTES, '불러오는 중에 씀');
      await desk.wait(3000);
      hide('hidden');
      desk.shot();
      await desk.wait(30000);
    });
    expect(saves(shots[2]!)).toHaveLength(saves(shots[1]!).length);
  });

  it('끊긴 동안 이 기기에만 쓴 글을 묻고, 이어쓰면 이어서 저장한다', async () => {
    const { result, last } = await same(ADD, async (desk) => {
      await writeOffline(desk);
      await desk.reload(ADD);
      const before = values();
      desk.shot();
      press(RESUME);
      await desk.wait(500);
      desk.server.online = true;
      desk.type(NOTES, '덧붙임');
      await desk.wait(2500);
      return [before, values()];
    });
    expect(result).toEqual([[true, '', ''], [false, '홍길동', '덧붙임']]);
    expect(saves(last).slice(-1)[0]!).toMatchObject({ order_id: 0, notes: '덧붙임' });
  });

  it('이 기기의 글에 서버 초안이 있으면 그 초안에 이어 적는다', async () => {
    const { result, last } = await same(ADD, async (desk) => {
      desk.type(NAME, '홍길동');
      await desk.wait(2500);
      desk.server.online = false;
      desk.type(NOTES, '끊긴 동안');
      await desk.wait(3000);
      await desk.reload(ADD);
      desk.server.online = true;
      press(RESUME);
      await desk.wait(500);
      return values();
    });
    expect(result).toEqual([false, '홍길동', '끊긴 동안']);
    expect(saves(last).slice(-1)[0]!).toMatchObject({ order_id: 501, notes: '끊긴 동안' });
  });

  it('서버 초안보다 새 글이 이 기기에 있으면 불러온 뒤 얹는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      desk.type(NAME, '홍길동');
      await desk.wait(2500);
      desk.server.online = false;
      desk.type(NOTES, '끊긴 동안');
      await desk.wait(3000);
      desk.server.online = true;
      await desk.reload(ADD);
      desk.shot();
      press(RESUME);
      await desk.wait(500);
      return [values(), desk.server.draft?.notes];
    });
    expect(result).toEqual([[false, '홍길동', '끊긴 동안'], '끊긴 동안']);
  });

  it('끊긴 채 여러 번 새로 써도 셋까지 남기고, 하나씩 버리며 다음 것을 묻는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      for (const name of ['하나', '둘', '셋', '넷']) { await writeOffline(desk, name); await desk.reload(ADD); }
      const left = [kept<unknown[]>(`${KEY.add}:waiting`)!.length];
      while (asking() && left.length < 6) {
        press(DISCARD);
        await desk.wait(10);
        left.push(kept<unknown[]>(`${KEY.add}:waiting`)?.length ?? 0);
      }
      return left;
    });
    expect(result).toEqual([3, 2, 1, 0]);
  });

  it('끊긴 채 새로 쓰던 글을 두고 이어쓰면 새로 쓴 글도 다음에 묻는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      await writeOffline(desk);
      await desk.reload(ADD);
      desk.type(NAME, '김철수');
      press(RESUME);
      await desk.wait(500);
      const now = values();
      await desk.reload(ADD);
      return [now[1], kept<unknown[]>(`${KEY.add}:waiting`)!.length];
    });
    expect(result).toEqual(['홍길동', 2]);
  });

  it('이미 저장된 주문의 옛 글이면 그 주문을 덮지 않고 새로 쓴다', async () => {
    const { last } = await same(ADD, async (desk) => {
      desk.type(NAME, '홍길동');
      await desk.wait(2500);
      desk.server.online = false;
      desk.type(NOTES, '끊긴 동안');
      await desk.wait(3000);
      desk.server.draft = null;
      desk.server.orders[501] = { mutation_version: 3, structured_data: {} };
      desk.server.online = true;
      await desk.reload(ADD);
      press(RESUME);
      await desk.wait(500);
      desk.type(NAME, '김철수');
      await desk.wait(2500);
    });
    expect(saves(last).slice(-1)[0]!.order_id).toBe(0);
  });

  it('직원을 가리지 않던 옛 자리를 지운다', async () => {
    const { result } = await same(ADD, async ({ reload }) => {
      localStorage.setItem(KEY.legacy, '{}');
      await reload(ADD);
      return localStorage.getItem(KEY.legacy);
    });
    expect(result).toBeNull();
  });
});

describe('저장된 주문', () => {
  it('고친 것만 0.7초 뒤 이 기기에 적고 서버에는 보내지 않는다', async () => {
    const { shots, last } = await same(EDIT, async (desk) => {
      desk.type(NOTES, '고침');
      await desk.wait(699);
      desk.shot();
      await desk.wait(1);
      desk.shot();
      await editNotes(desk, '저장된 메모');
    });
    expect(shots.map((one) => KEY.edit in one.kept)).toEqual([false, false, true, false]);
    expect(shots.map((one) => one.dirty)).toEqual([[false, false], [true, true], [true, true], [false, false]]);
    expect(JSON.parse(shots[2]!.kept[KEY.edit]!)).toMatchObject({ format: 2, base_version: 5, base_stage: 'RECEIVED', order_id: 31 });
    expect(saves(last)).toEqual([]);
  });

  it.each(['blur', 'beforeunload', 'hidden'])('%s 때 바로 적는다', async (how) => {
    const { last } = await same(EDIT, ({ type }) => {
      type(NOTES, '고침');
      if (how === 'blur') el(NOTES).dispatchEvent(new Event('blur'));
      else if (how === 'hidden') hide('hidden');
      else tell(how, window);
    });
    expect(KEY.edit in last.kept).toBe(true);
  });

  it('이어쓰면 고칠 때 본 버전 번호로 저장한다', async () => {
    const { result, last } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      Object.assign(desk.server.orders[31]!, { mutation_version: 8, notes: '남이 고침' });
      await desk.reload(EDIT);
      const before = values();
      desk.shot();
      press(RESUME);
      await desk.wait(500);
      return [before, values()];
    });
    expect(result).toEqual([[true, '홍길동', '남이 고침'], [false, '홍길동', '고침']]);
    expect(last.order[1]).toBe(5);
  });

  it('버전 번호를 모르는 옛 작업본을 이어쓰면 번호를 비운다', async () => {
    const { last } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      localStorage.setItem(KEY.edit, JSON.stringify({ ...kept(KEY.edit), base_version: undefined, format: undefined }));
      await desk.reload(EDIT);
      press(RESUME);
      await desk.wait(500);
    });
    expect(last.order[1]).toBeNull();
  });

  it('버리면 이 기기에서만 지운다', async () => {
    const { result, last } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      await desk.reload(EDIT);
      press(DISCARD);
      await desk.wait(500);
      return values();
    });
    expect(result).toEqual([false, '홍길동', '저장된 메모']);
    expect(last.kept).toEqual({});
  });

  it('안내를 둔 채 고치던 글은 이어쓸 때 따로 둔다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '첫째');
      await desk.reload(EDIT);
      await editNotes(desk, '둘째');
      desk.shot();
      press(RESUME);
      await desk.wait(500);
      desk.shot();
      const now = values();
      await desk.reload(EDIT);
      return [now, kept<{ payload: { notes: string } }[]>(`${KEY.edit}:waiting`)!.map((one) => one.payload.notes)];
    });
    expect(result).toEqual([[false, '홍길동', '첫째'], ['첫째', '둘째']]);
  });

  it('올려 둔 단계를 살려 이어쓴다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      desk.type('#erp-workflow-stage', 'MEASURE');
      await desk.wait(700);
      await desk.reload(EDIT);
      press(RESUME);
      await desk.wait(500);
      return el('#erp-workflow-stage').value;
    });
    expect(result).toBe('MEASURE');
  });

  it('이 화면이 적은 것이 아니면 안내에 답하기 전에 지우지 않는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      const other = kept(KEY.edit)!;
      other.payload = { ...(other.payload as object), draft_token: '다른 창' };
      localStorage.setItem(KEY.edit, JSON.stringify(other));
      await editNotes(desk, '저장된 메모');
      return edited();
    });
    expect(result).toBe('고침');
  });

  it('저장 공간이 차도 멈추지 않는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      const own = localStorage;
      vi.stubGlobal('localStorage', { getItem: (key: string) => own.getItem(key), removeItem: () => undefined, setItem: () => { throw new Error('참'); } });
      await editNotes(desk, '고침');
      vi.unstubAllGlobals();
      return [edited(), el('#erp-autosave-indicator').textContent];
    });
    expect(result).toEqual([undefined, '']);
  });

  it('직원을 모르면 이름 없는 자리에 적는다', async () => {
    const { last } = await same(EDIT, async (desk) => {
      el('#erp-order-config').dataset.currentUserId = 'x7';
      await editNotes(desk, '고침');
    });
    expect(Object.keys(last.kept)).toEqual(['foms:erp-add-autosave:v1:edit:anon:o31']);
  });

  it('주문 번호가 화면에만 적혀 있어도 그 주문의 자리에 적는다', async () => {
    const { last } = await same(EDIT, async (desk) => {
      Object.assign(window, { ORDER_ID: 0, __ERP_ORDER_DRAFT_MODE: false });
      await editNotes(desk, '고침');
    });
    expect(KEY.edit in last.kept).toBe(true);
  });

  it('제품 단가가 붙은 주문은 열어만 봐도 덮지 말라고 답하되, 작업본은 남기지 않는다', async () => {
    const { last } = await same(EDIT, async ({ type, wait, autosave }) => {
      let time = 0;
      Object.assign(window, {
        ERP_SPEC_PICKER_ENABLED: true,
        ErpSpecCalc: { collectPricing: (_: HTMLElement, item: Record<string, unknown>) => { item.pricing = { computed_at: ++time }; } },
      });
      el('#erp-items').innerHTML = '<div class="erp-item-row"><input data-erp="product_name" value="붙박이장"></div>';
      autosave.recaptureBaseline();
      type(NOTES, '저장된 메모');
      await wait(700);
    });
    expect(last.dirty).toEqual([true, false]);
    expect(last.kept).toEqual({});
  });
});

describe('저장 단추', () => {
  const save = async (desk: Desk, during?: () => void) => {
    tell('erp:order-saving');
    during?.();
    Object.assign(window, { __erpLastMutationVersion: 6 });
    tell('erp:order-saved');
    await desk.wait(0);
  };

  it('저장이 끝나면 작업본을 지우고 떠날 때 다시 적지 않는다', async () => {
    const { shots } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      await save(desk);
      desk.shot();
      tell('beforeunload', window);
    });
    expect(shots.slice(1).map((one) => [one.kept, one.dirty])).toEqual([[{}, [false, false]], [{}, [false, false]]]);
  });

  it('저장하는 동안 더 쓴 글은 작업본에 남긴다', async () => {
    const { result, last } = await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      await save(desk, () => { desk.type(NOTES, '더 씀'); });
      return edited();
    });
    expect(result).toBe('더 씀');
    expect(last.dirty).toEqual([true, true]);
  });

  it('저장이 안 끝나면 누를 때까지 쓴 것이 작업본에 남고, 저절로 저장하지 않는다', async () => {
    const { result, last } = await same(ADD, async (desk) => {
      desk.type(NAME, '홍길동');
      await desk.wait(700);
      tell('erp:order-saving');
      hide('hidden');
      await desk.wait(5000);
      return !!kept(KEY.add);
    });
    expect(result).toBe(true);
    expect(last.sent).toHaveLength(1);
  });

  it('답을 안 한 작업본에는 방금 저장한 것과 번호를 옮겨 적는다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '먼저 쓰던 글');
      await desk.reload(EDIT);
      desk.type(NAME, '이영희');
      await save(desk);
      const [snap] = kept<{ base_version: number; payload: { notes: string; structured_data: { parties: { customer: { name: string } } } } }[]>(`${KEY.edit}:waiting`)!;
      return [snap!.base_version, snap!.payload.notes, snap!.payload.structured_data.parties.customer.name];
    });
    expect(result).toEqual([6, '먼저 쓰던 글', '이영희']);
  });

  it('같은 칸을 둘 다 고쳤으면 번호를 옮기지 않아 다음에 묻게 한다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '먼저 쓰던 글');
      await desk.reload(EDIT);
      desk.type(NOTES, '새로 쓴 글');
      await save(desk);
      const [snap] = kept<{ base_version: number; payload: { notes: string } }[]>(`${KEY.edit}:waiting`)!;
      return [snap!.base_version, snap!.payload.notes];
    });
    expect(result).toEqual([5, '먼저 쓰던 글']);
  });

  it('새 주문을 저장하면 그 작업본만 지운다', async () => {
    const { result } = await same(ADD, async (desk) => {
      desk.type(NAME, '홍길동');
      await desk.wait(2500);
      await save(desk);
      const mine = kept(KEY.add);
      localStorage.setItem(KEY.add, JSON.stringify({ ts: 1, order_id: 77, payload: { draft_token: '다른 창' } }));
      await save(desk);
      return [mine, !!kept(KEY.add)];
    });
    expect(result).toEqual([null, true]);
  });
});

describe('다른 스크립트가 부르는 이름', () => {
  it('이름 일곱을 모두 건다', async () => {
    const { last } = await same(ADD, () => undefined);
    expect(last.names).toEqual(['clearLocal', 'saveServer', 'start', 'isDirty', 'hasUnsavedEdits', 'recaptureBaseline', 'followRecordVersion']);
  });

  it('새 주문의 글을 지우고, 다시 시작해도 듣기를 두 번 묶지 않는다', async () => {
    const { result, last } = await same(ADD, async ({ type, wait, autosave }) => {
      autosave.start();
      press('#erp-order-tab');
      tell('shown.bs.tab', el('#erp-order-tab'));
      type(NAME, '홍길동');
      await wait(700);
      autosave.clearLocal();
      const now = kept(KEY.add);
      tell('beforeunload', window);
      return now;
    });
    expect(result).toBeNull();
    expect(last.sent.filter((one) => (one as string[])[0] === '띄워 보냄')).toHaveLength(1);
  });

  it('지금 모습을 고치기 전으로 다시 삼는다', async () => {
    const { shots } = await same(EDIT, ({ type, autosave, shot }) => {
      type(NOTES, '고침');
      shot();
      autosave.recaptureBaseline();
    });
    expect(shots.map((one) => one.dirty)).toEqual([[false, false], [true, true], [false, false]]);
  });

  it('올라간 버전 번호를 쓰던 작업본과 기다리는 작업본에 옮긴다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      await editNotes(desk, '첫째');
      await desk.reload(EDIT);
      await editNotes(desk, '둘째');
      const versions = () => [kept(KEY.edit)?.base_version, kept<{ base_version: number }[]>(`${KEY.edit}:waiting`)![0]!.base_version];
      desk.autosave.followRecordVersion(4, 9);
      const other = versions();
      desk.autosave.followRecordVersion(5, 9);
      return [other, versions()];
    });
    expect(result).toEqual([[5, 5], [9, 9]]);
  });

  it('새 주문에서는 버전 번호를 옮기지 않는다', async () => {
    const { result } = await same(ADD, async (desk) => {
      localStorage.setItem(KEY.add, JSON.stringify({ ts: 1, order_id: 0, base_version: 5, payload: { draft_token: 'ㄱ' } }));
      desk.autosave.followRecordVersion(5, 9);
      return kept(KEY.add)?.base_version;
    });
    expect(result).toBe(5);
  });
});

describe('서버 내용이 늦게 올 때', () => {
  it.each([
    ['다 왔다고 알릴 때까지', 31, true, 750], ['끝내 안 와도 6초쯤 뒤', 31, false, 6150], ['주문 번호가 없으면 9초쯤 뒤 그만', 0, false, 20000],
  ])('%s 기다렸다가 지켜본다', async (_, id, arrives, until) => {
    const late = { order: 31, loaded: false };
    const { result } = await same(late, async ({ type, wait }) => {
      const card = document.querySelector('.card')!;
      if (!id) { card.setAttribute('data-erp-order-id', '0'); Object.assign(window, { ORDER_ID: 0, __ERP_ORDER_DRAFT_MODE: false }); }
      const seen: number[] = [];
      for (let at = 200; at < until + 3000; at += 150) {
        if (arrives && at >= 650) Object.assign(window, { __erpStructuredLoadSucceeded: true });
        type(NOTES, `글 ${at}`);
        el(NOTES).dispatchEvent(new Event('blur'));
        if (kept(KEY.edit)) { seen.push(at); break; }
        await wait(150);
      }
      return seen;
    });
    expect(result).toHaveLength(id ? 1 : 0);
  });

  it('주문서를 쓰지 않는 화면에서는 시작하지 않는다', async () => {
    const { last } = await same({ order: 0, html: '<p>다른 화면</p>' }, async ({ wait, autosave }) => {
      Object.assign(window, { ERP_ORDER_ENABLED: false });
      autosave.start();
      await wait(3000);
    });
    expect(last.dirty).toEqual([false, true]);
  });
});

describe('화면을 갈아 끼울 때', () => {
  const LIST = { order: 0, html: '<p>주문 목록</p>', loaded: false };

  it('끊긴 채 고치고 다른 화면에 갔다가, 이어진 뒤 돌아와 새로 고친다', async () => {
    const { result } = await same(EDIT, async (desk) => {
      desk.server.online = false;
      await editNotes(desk, '끊긴 동안 고침');
      await desk.go(LIST);
      desk.shot();
      desk.server.online = true;
      tell('online', window);
      await desk.go(EDIT);
      desk.shot();
      const back = values();
      await editNotes(desk, '돌아와 고침');
      desk.shot();
      await desk.reload(EDIT);
      desk.shot();
      const fresh = values();
      press(RESUME);
      await desk.wait(500);
      return [back, fresh, values()];
    });
    expect(result).toEqual([[false, '홍길동', '저장된 메모'], [true, '홍길동', '저장된 메모'], [false, '홍길동', '끊긴 동안 고침']]);
  });

  it('끊긴 채 새 주문을 쓰고 다른 화면에 갔다가, 이어진 뒤 돌아와 새로 고친다', async () => {
    const { result } = await same(ADD, async (desk) => {
      await writeOffline(desk);
      await desk.go(LIST);
      desk.server.online = true;
      tell('online', window);
      await desk.wait(500);
      desk.shot();
      await desk.go(ADD);
      desk.type(NAME, '김철수');
      await desk.wait(3000);
      desk.shot();
      await desk.reload(ADD);
      const fresh = asking();
      press(RESUME);
      await desk.wait(500);
      return [fresh, el(NAME).value];
    });
    expect(result).toEqual([true, '홍길동']);
  });

  it('저장이 끝나기 전에 옮겼다가 돌아와 같은 칸을 고친다', async () => {
    await same(ADD, async (desk) => {
      desk.server.slow = 2000;
      desk.type(NAME, '홍길동');
      await desk.wait(2600);
      desk.server.slow = 0; // 앞 저장의 답만 늦는다
      await desk.go(EDIT);
      desk.shot();
      await desk.go(ADD);
      desk.type(NAME, '김철수');
      await desk.wait(6000);
    });
  });

  it('기다리던 저장이 있는 채 다른 주문으로 옮긴다', async () => {
    await same(EDIT, async (desk) => {
      desk.type(NOTES, '고침');
      await desk.wait(300);
      await desk.go({ order: 32 });
      await desk.wait(1000);
      desk.shot();
      desk.type(NOTES, '다른 주문');
      hide('hidden');
      await desk.wait(1000);
    });
  });

  it('이어쓸지 묻는 띠가 떠 있을 때 옮겼다가 돌아온다', async () => {
    await same(EDIT, async (desk) => {
      await editNotes(desk, '고침');
      await desk.reload(EDIT);
      await desk.go({ order: 32 });
      desk.shot();
      await desk.go(EDIT);
      desk.shot();
      await desk.reload(EDIT);
      press(RESUME);
      await desk.wait(500);
    });
  });
});
