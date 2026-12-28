/** AS 접수 창이 옛 스크립트와 똑같이 열리고 보내는지 견준다. */
import { expect, it, vi } from 'vitest';
import { answers, check, click, el, file, onlyNew, PAGE, same, saveAnswers, set } from './e3-5-both';
import type { Side } from './e3-5-both';
import { asked } from './old-shared';

const CLOSED = { ordinal: 2, max_round: 3, received_date: '2026-01-02', completed_date: '2026-01-09', symptom_text: '문짝 처짐', billing_text: '무상' };
const DONE = { cycle_status: 'COMPLETED', last_closed_cycle: CLOSED };
const doc = (more: object = {}) => ({ workflow: { stage: ' CS ' }, shipment: { as_content: ' 지난 증상 ' }, ...more });
const REGISTER = '/api/orders/7/as/register';
const autosave = (dirty: boolean) => ({ hasUnsavedEdits: () => dirty, recaptureBaseline: () => { asked.push('기준 옮김'); } });

/** 창을 묶고 열어 내용을 적는다. */
function fill({ api }: Side, stage = 'CS') {
  api.init();
  api.open(7, stage);
  el<HTMLTextAreaElement>('#as-receive-content').value = ' 경첩이 빠짐 ';
}
const bodyOf = (list: unknown[]) => JSON.parse((list as unknown[][]).find((one) => one[0] === REGISTER)![3] as string);

it('AS 상태마다 제목 · 단추 · 보이는 칸을 맞춘다', async () => {
  const cycles = [
    undefined, null, {}, DONE, { cycle_status: 'RECEIVED', cycle_no: 3 }, { cycle_status: 'IN_PROGRESS', cycle_no: 1, last_closed_cycle: CLOSED },
    { cycle_status: 'COMPLETED' }, { last_closed_cycle: { ordinal: 1, max_round: 1 } }, { last_closed_cycle: '글' },
    { cycle_status: 'COMPLETED', last_closed_cycle: { history_unknown: true, ordinal: 0, completed_date: '2025-01-01' } },
  ];
  const { shots } = await same(({ api, shot }) => {
    for (const cycle of cycles) {
      for (const reregister of [false, true]) {
        for (const stage of ['CS', ' drawing ', '', null]) {
          set({ __erpAsCycle: cycle, __erpLastStructuredData: doc() });
          el('#as-receive-recurrence').checked = true;
          el('#as-receive-installer-fault').checked = true;
          el('#as-billing-paid').checked = true;
          el('#as-receive-amount').value = '5000';
          el<HTMLDetailsElement>('#as-receive-prev-wrap').open = true;
          api.open(7, stage, { reregister });
          shot();
        }
      }
    }
    return [api.open(0, 'CS'), api.open(-1, 'CS')];
  });
  expect(new Set(shots.map((one) => one.html)).size).toBeGreaterThan(12);
});

it('창이 없으면 열지 않는다', async () => {
  const { result } = await same(({ api }) => { api.init(); return api.open(7, 'CS'); }, '<p></p>');
  expect(result).toBe(false);
});

it('닫았다 다시 열면 쓰던 것을 두고 다른 주문이면 비운다', async () => {
  const { shots } = await same((side) => {
    set({ fomsAsReceiveDraft: { restore: (...words: unknown[]) => asked.push(['되살림', ...words]) }, __erpLastStructuredData: doc() });
    fill(side);
    el('#as-receive-worker-names').value = '김철수';
    side.api.open(7, 'CS');
    side.shot();
    side.api.open(8, 'CS');
  });
  expect(JSON.stringify(shots[0]!.cells)).toContain('경첩이 빠짐');
  expect(JSON.stringify(shots[1]!.cells)).not.toContain('경첩이 빠짐');
});

it('도면 부탁 줄은 시공이 끝난 주문에서만 보이고 열린 도면이 있으면 안내만 보인다', async () => {
  await same(({ api, shot }) => {
    for (const stage of ['CS', 'completed', '완료', 'DRAWING', null]) {
      for (const status of [null, 'WAITING', 'IN_PROGRESS', 'TRANSFERRED', 'RETURNED', 'CONFIRMED']) {
        set({ __erpLastStructuredData: { workflow: { stage }, as_drawing_status: status } });
        el<HTMLTextAreaElement>('#as-receive-drawing-memo').value = '메모';
        api.open(7, 'CS');
        shot();
        check('#as-receive-drawing-request');
        shot();
      }
    }
    set({ __erpLastStructuredData: null });
    api.open(7);
  });
});

it('상차일은 지방 주문에서만 보인다', async () => {
  const { shots } = await same(({ api, shot }) => {
    set({ __erpShippingScheduledDate: '2026-05-05' });
    api.open(7);
    shot();
    el('#erp-regional-order').checked = true;
    api.open(7);
  });
  expect(shots[0]!.html).not.toEqual(shots[1]!.html);
});

it('AS 기사 목록을 한 번만 받는다', async () => {
  const { last } = await same(async ({ api }) => {
    const replies = [{ success: false }, new Error('끊김'), { success: true, settings: { construction_workers: ['홍길동', ' 김철수'], as_technicians: ['이영희', '홍길동'] } }];
    answers({ 'shipment-settings': () => replies.shift() });
    for (let i = 0; i < 4; i += 1) {
      api.open(7);
      await click('#as-receive-worker-wrap');
    }
  });
  expect(last.html.match(/<option value="이영희">/g)).toHaveLength(1);
  expect(last.asked.filter((one) => String((one as unknown[])[0]).endsWith('shipment-settings'))).toHaveLength(3);
});

it('재접수 주소로 오면 창을 열고 주소에서 지운다', async () => {
  for (const url of ['/orders/7?tab=a&as_reintake=1#here', '/orders/7?as_reintake=1', '/orders/7?as_reintake=0', '/orders/7']) {
    await same(({ api }) => {
      window.history.replaceState(null, '', url);
      set({ ORDER_ID: 7, __erpAsCycle: DONE, __erpLastStructuredData: doc() });
      return [api.fromUrl(), window.location.pathname + window.location.search + window.location.hash];
    });
  }
  const { result } = await same(({ api }) => {
    window.history.replaceState(null, '', '/?as_reintake=1');
    vi.spyOn(window.history, 'replaceState').mockImplementation(() => { throw new Error('막힘'); });
    return api.fromUrl();
  }, `<input id="order_id" value="7">${PAGE}`);
  expect(typeof result).toBe('boolean');
});

it('여는 단추 두 가지가 저마다 맞는 창을 연다', async () => {
  for (const button of ['[data-erp-as-receive-open]', '[data-erp-as-reregister-open]']) {
    const { shots } = await same(async ({ api, shot }) => {
      set({ __erpLastStructuredData: doc(), __erpStructuredLoadSucceeded: false });
      api.init();
      api.init();
      await click(button);
      shot();
      set({ __erpStructuredLoadSucceeded: true });
      await click(button);
      shot();
      el('#asReceiveModal').id = 'gone';
      await click(button);
    });
    expect(shots[2]!.alerts).toHaveLength(2);
    expect(shots[1]!.asked.filter((one) => (one as unknown[])[0] === '창 열기')).toHaveLength(1);
  }
});

it('정해진 비용은 보여 주고 잠그며 다시 접수할 때는 푼다', async () => {
  const bills = [null, { type: 'paid', amount: 30000 }, { type: 'paid', amount: 0 }, { type: 'undecided', amount: null }, {}, [], '무상'];
  await same(({ api, shot }) => {
    api.init();
    for (const cycle of [null, DONE, { cycle_status: 'COMPLETED', last_closed_cycle: { ordinal: 1 } }]) {
      for (const bill of bills) {
        set({ __erpAsCycle: cycle, __erpLastStructuredData: { shipment: { as_billing: bill } } });
        api.open(7);
        shot();
      }
    }
    check('#as-billing-paid');
    shot();
    check('#as-billing-free');
  });
});

it('비용이 비어 있으면 무상을 고른다', async () => {
  const { last } = await same(({ api, shot }) => {
    el('#as-billing-free').checked = false;
    api.init();
    shot();
    el('#as-billing-paid').checked = true;
    api.init();
  });
  expect(last.cells.find(([id]) => id === 'as-billing-paid')![2]).toBe(true);
  await same(({ api }) => { api.init(); }, PAGE.replace('id="as-billing-free" value="free" checked', 'id="as-billing-free" value="none"'));
});

it('가장 늦은 시공일부터 몇 달인지 보인다', async () => {
  vi.useFakeTimers({ now: new Date(2026, 5, 20), toFake: ['Date'] });
  const { shots } = await same(({ api, shot }) => {
    api.init();
    for (const day of ['2026-03-14, 2025-12-13', '2026-01-01', '2027-01-01', '', '2026-13-45', '미정']) {
      el('#erp-construction-date').value = day;
      api.open(7);
      shot();
    }
  });
  vi.useRealTimers();
  expect(shots[0]!.html).toContain('시공 후 3개월 경과');
});

it('지난 증상을 불러오고 지운다', async () => {
  const { shots } = await same(async ({ api, shot }) => {
    set({ __erpAsCycle: DONE, __erpLastStructuredData: doc() });
    api.init();
    api.open(7);
    await click('#as-receive-load-prev');
    shot();
    await click('#as-receive-clear-content');
  });
  expect(JSON.stringify(shots[0]!.cells)).toContain('지난 증상');
});

it('접수하지 않고 닫으면 단계 칸을 되돌린다', async () => {
  const { shots } = await same(({ api, shot }) => {
    api.init();
    for (const [prev, submitted] of [['CS', false], ['CS', true], ['', false], ['CS', undefined]] as const) {
      api.open(7, prev);
      el('#erp-workflow-stage').value = 'CONSTRUCTION';
      set({ __erpAsReceiveSubmitted: submitted });
      el('#asReceiveModal').dispatchEvent(new Event('hidden.bs.modal'));
      shot();
    }
  });
  expect(shots[0]!.cells.find(([id]) => id === 'erp-workflow-stage')![1]).toBe('CS');
});

const PHOTOS = () => [file('가 "1".png', 'image/png'), file('나.mp4', 'video/mp4', 11 * 1024 * 1024), file('다.mp4', 'video/mp4', 10 * 1024 * 1024), file('라.pdf', 'application/pdf')];

it('고른 파일을 카드로 보여 주고 지운다', async () => {
  const { shots } = await same(async ({ api, shot }) => {
    api.init();
    api.preview(PHOTOS());
    shot();
    api.append(PHOTOS().slice(0, 2));
    shot();
    api.append(null);
    await click('#as-receive-preview [data-idx="0"]');
    shot();
    vi.stubGlobal('DataTransfer', undefined);
    api.append(PHOTOS());
    shot();
    vi.unstubAllGlobals();
    el('#as-receive-files').dispatchEvent(new Event('change'));
    shot();
    api.preview(PHOTOS());
    el('#as-receive-files').remove();
    api.append(PHOTOS());
    await click('#as-receive-preview [data-idx="1"]');
  }, `<span id="erp-attachments-status"></span>${PAGE}`);
  expect(shots[0]!.html).toContain('10MB 초과');
  await same(({ api }) => { api.init(); api.preview(PHOTOS()); }, PAGE.replace('id="as-receive-preview"', ''));
});

/** 차례를 바꾸는 스크립트 흉내. */
function orderScript() {
  let list: File[] = [];
  set({ fomsAsAttachmentOrder: { mount: (box: HTMLElement, { onChange }: { onChange: (files: File[]) => void }) => {
    const put = (files: File[]) => { list = files; asked.push(['차례', box.id, ...files.map((f) => f.name)]); onChange(list); };
    return { getFiles: () => [...list].reverse(), setFiles: put, addFiles: (files: File[]) => put([...list, ...files]), clear: () => put([]) };
  } } });
}

it('차례를 바꾸는 목록이 있으면 거기에 넣고 초안을 남긴다', async () => {
  const { last } = await same(({ api, shot }) => {
    orderScript();
    set({ fomsAsReceiveDraft: { restore: () => {}, scheduleSave: () => asked.push('초안') } });
    api.init();
    api.preview(PHOTOS());
    api.append([file('마.png', 'image/png')]);
    api.append(null);
    shot();
    api.open(9);
  });
  expect(last.asked).toContain('초안');
  expect(last.pasted).toEqual([]);
});

it('빈 내용이나 모르는 주문은 보내지 않는다', async () => {
  const { last } = await same(async ({ api }) => {
    api.init();
    await click('#as-receive-submit-btn');
    el<HTMLTextAreaElement>('#as-receive-content').value = '내용';
    await click('#as-receive-submit-btn');
  });
  expect(last.alerts).toHaveLength(2);
});

it('고른 것을 빠짐없이 접수 글에 담는다', async () => {
  const cases: [object | null, string, () => void][] = [
    [null, 'CS', () => {}],
    [null, 'DRAWING', () => { el('#as-receive-worker-names').value = '홍길동'; }],
    [null, 'CS', () => { el('#as-receive-worker-names').value = '홍길동, 김철수'; check('#as-receive-installer-fault'); check('#as-receive-recurrence'); }],
    [DONE, 'CS', () => { check('#as-receive-recurrence'); check('#as-receive-installer-fault'); check('#as-billing-paid'); el('#as-receive-amount').value = '5000'; }],
    [{ cycle_status: 'RECEIVED' }, 'CS', () => { check('#as-receive-recurrence'); check('#as-receive-installer-fault'); el('#as-receive-worker-names').value = '홍길동'; }],
    [null, 'CS', () => { check('#as-billing-paid'); el('#as-receive-amount').value = '-3'; }],
    [null, 'CS', () => { check('#as-billing-paid'); el('#as-receive-amount').value = '0'; }],
    [null, 'CS', () => { check('#as-billing-paid'); }],
    [null, 'CS', () => { check('#as-receive-drawing-request'); el<HTMLTextAreaElement>('#as-receive-drawing-memo').value = ' 정확히 '; }],
    [null, 'CS', () => { check('#as-receive-drawing-request'); el('#as-receive-drawing-request').disabled = true; }],
    [null, 'CS', () => { el('#as-receive-shipping-date').value = '2026-07-01'; }],
    [null, 'CS', () => { check('#erp-regional-order'); el('#as-receive-shipping-date').value = '2026-07-01'; }],
  ];
  const bodies = [];
  for (const [cycle, stage, pick] of cases) {
    const { last } = await same(async (side) => {
      set({ __erpAsCycle: cycle, __erpLastStructuredData: doc() });
      answers({ [REGISTER]: { success: true, new_status: 'AS' } });
      fill(side, stage);
      pick();
      await click('#as-receive-submit-btn');
    });
    bodies.push(bodyOf(last.asked));
  }
  expect(bodies[3]).toEqual({ as_content: '경첩이 빠짐', billing_type: 'paid', amount: 5000, recurrence: true, installer_fault: true });
  expect(bodies[11].shipping_scheduled_date).toBe('2026-07-01');
});

it('시공 완료를 묻는 창의 답을 따르고 닫으면 멈춘다', async () => {
  for (const reply of ['yes', 'no', 'cancel']) {
    const { last } = await same(async (side) => {
      set({ __erpLastStructuredData: doc(), FomsAsFinishAsk: {
        ask: async (id: number, host: HTMLElement) => { asked.push(['묻기', id, host.id]); return reply; },
        resultNote: (given: string, data: { new_status: string }) => ` · ${given} ${data.new_status}`,
      }, FOMS_STAGE_OVERRIDE: { noteServerStage: (stage: string) => asked.push(['단계', stage]) } });
      answers({ [REGISTER]: { success: true, new_status: 'AS_RECEIVED', main_flow_closed: reply === 'yes' } });
      fill(side);
      await click('#as-receive-submit-btn');
    });
    expect(last.asked.some((one) => (one as unknown[])[0] === REGISTER)).toBe(reply !== 'cancel');
    expect(last.asked.some((one) => (one as unknown[])[0] === '단계')).toBe(reply === 'yes');
  }
});

it('접수 답에 맞춰 화면과 저장 번호를 고치고 고치던 것이 없으면 새 값만 받는다', async () => {
  const replies = [
    { mutation_version: 6, base_mutation_version: 5, construction_workers: [], as_main_names: ['홍길동'], as_history_line: '이력', as_drawing: 'opened' },
    { mutation_version: 8, base_mutation_version: 7, construction_workers: ['김철수'], as_drawing: 'already_open' },
    { mutation_version: null },
  ];
  for (const reply of replies) {
    for (const saver of [undefined, autosave(false), autosave(true)]) {
      for (const saved of [doc(), null, { workflow: '글', shipment: null }]) {
        await same(async (side) => {
          set({ __erpLastStructuredData: structuredClone(saved), __erpLastMutationVersion: 5, fomsErpAutosave: saver,
            fomsAsReceiveDraft: { restore: () => {}, clear: (id: number) => asked.push(['초안 지움', id]) } });
          answers({ [REGISTER]: { success: true, new_status: 'AS', ...reply } });
          fill(side);
          check('#erp-regional-order');
          el('#as-receive-shipping-date').value = '2026-07-01';
          await click('#as-receive-submit-btn');
        });
      }
    }
  }
});

it('접수나 저장이 안 되면 까닭을 알린다', async () => {
  for (const reply of [{ success: false, message: '권한이 없습니다' }, { success: false }, new Error(''), new Error('끊김')]) {
    const { last } = await same(async (side) => { answers({ [REGISTER]: reply }); fill(side); await click('#as-receive-submit-btn'); });
    expect(last.alerts).toHaveLength(1);
  }
  for (const saved of [undefined, {}, { success: false, declined: true }, { success: true }]) {
    const { last } = await same(async (side) => {
      saveAnswers(saved);
      answers({ [REGISTER]: { success: true } });
      fill(side);
      await click('#as-receive-submit-btn');
    });
    expect(last.after).toHaveLength(1);
  }
});

it('사진을 한꺼번에 올리고 없으면 한 장씩 올린다', async () => {
  for (const kind of [undefined, '', 'drawing', 'etc']) {
    for (const logId of [undefined, 31]) {
      for (const way of ['batch', 'one', 'fail', 'shrink', 'broken']) {
        const { last } = await same(async (side) => {
          const upload = async (options: Record<string, (info: object) => void>) => {
            asked.push(['한꺼번에', JSON.stringify(options), (options.files as unknown as File[]).map((f) => f.name)]);
            options.onPrepareProgress!({ done: 1, total: 4 }); side.shot();
            options.onUploadProgress!({ done: 1.6, total: 4 }); side.shot();
            return { ok: 1, total: 4, results: [] };
          };
          const shrink = async (one: File, options: object) => {
            asked.push(['줄임', one.name, options]);
            if (way === 'broken') throw new Error('못 줄임');
            return new File(['a'], `줄인 ${one.name}`);
          };
          set({ USE_DIRECT_UPLOAD: way === 'batch' ? true : undefined, fomsAsKindValue: kind === undefined ? undefined : () => kind,
            fomsUploadOrderAttachmentsBatch: way === 'batch' ? upload : undefined, compressImageFile: way === 'shrink' || way === 'broken' ? shrink : undefined });
          let count = 0;
          answers({ [REGISTER]: { success: true, reception_log_id: logId }, '/attachments': () => ({ success: way !== 'fail' || (count += 1) !== 2 }) });
          fill(side);
          side.api.append(PHOTOS());
          await click('#as-receive-submit-btn');
        });
        expect(last.alerts).toEqual([way === 'fail' ? '일부 AS 첨부 업로드에 실패했습니다.' : 'AS 접수 완료']);
      }
    }
  }
});

it('붙여 넣은 파일과 차례를 바꾼 목록을 먼저 올린다', async () => {
  for (const source of ['order', 'pasted', 'field']) {
    const { last } = await same(async (side) => {
      answers({ [REGISTER]: { success: true }, '/attachments': { success: true } });
      if (source === 'order') orderScript();
      fill(side);
      side.api.append([file(`${source}.png`, 'image/png'), file('둘째.png', 'image/png')]);
      if (source !== 'field') vi.stubGlobal('DataTransfer', undefined);
      if (source === 'pasted') side.api.append([file('붙임.png', 'image/png')]);
      await click('#as-receive-submit-btn');
      vi.unstubAllGlobals();
    });
    expect(JSON.stringify(last.asked)).toContain(`${source}.png`);
  }
});

it('화면을 갈아 끼우면 새 창도 묶이고 보내던 접수는 끝까지 간다', async () => {
  const { shots } = await same(async (side) => {
    let finish = (_: unknown) => {};
    set({ __erpLastStructuredData: doc() });
    answers({ [REGISTER]: () => new Promise((done) => { finish = done; }) });
    fill(side);
    await click('#as-receive-submit-btn');
    side.shot();
    await side.swap(PAGE);
    finish({ success: true, new_status: 'AS', construction_workers: [] });
    await click('[data-erp-as-receive-open]');
    side.shot();
    el<HTMLTextAreaElement>('#as-receive-content').value = '두 번째';
    answers({ [REGISTER]: { success: true } });
    await click('#as-receive-submit-btn');
  });
  const sent = shots[2]!.asked.filter((one) => (one as unknown[])[0] === REGISTER);
  expect(sent).toHaveLength(2);
});

it('창이 떠 있을 때 화면을 옮겨도 돌아온 화면의 창이 눌린다', async () => {
  const { last } = await same(async (side) => {
    fill(side);
    await side.swap('<p>다른 화면</p>');
    await side.swap(PAGE);
    side.api.open(7, 'CS');
    side.shot();
    await click('#as-receive-submit-btn');
  });
  expect(last.alerts.length + last.asked.length).toBeGreaterThan(1);
});

it('같은 창에 시작 함수를 두 번 불러도 접수는 한 번만 간다', async () => {
  const { shots } = await onlyNew(async (side) => {
    answers({ [REGISTER]: { success: true } });
    side.api.init();
    fill(side);
    await click('#as-receive-submit-btn');
  });
  expect(shots[0]!.asked.filter((one) => (one as unknown[])[0] === REGISTER)).toHaveLength(1);
});
