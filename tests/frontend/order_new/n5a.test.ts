/** 손님에게 안내를 보내는 창을 옛것과 새것으로 같은 화면에서 돌려 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ALIM, OK, ONLY, count, good, run, same, sent, type Kind, type Plan, type Setup, type Step } from './n5a-run';

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); vi.useRealTimers(); });

describe('알림톡 보내기', () => {
  it('미리보기를 열고 두 번 눌러도 한 번만 보낸다', async () => {
    const log = await same({ replies: [good(), sent()] }, async (ui) => {
      ui.push('#inner');
      ui.push(ALIM);
      ui.shot('saving');
      await ui.wait();
      ui.shot('sheet');
      ui.push(OK);
      ui.push(OK);
      ui.push('#backdrop');
      ui.shot('sending');
      await ui.wait();
      ui.shot('sent');
    });
    expect(count(log, 'fetch')).toBe(2);
    expect(count(log, 'flush')).toBe(1);
  });

  it.each([
    ['설정이 없다', good({ configured: false })],
    ['보낼 수 없다', good({ eligible: false, ineligible_reason: 'no_phone' })],
    ['본문이 비었다', good({ text: '' })],
    ['보낸 적이 있다', good({ last: { sent_at: '2026-01-02T03:04:05' } })],
    ['실패한 적이 있다', good({ last: { error: 'forbidden' } })],
    ['404', { status: 404, broken: true }],
    ['403', { status: 403, body: {} }],
    ['500', { status: 500, body: null }],
    ['답에 까닭이 있다', { body: { success: false, error: 'draft_not_found' } }],
    ['자료에 까닭이 있다', { body: { success: false, data: { error: 'no_phone' } } }],
    ['성공인데 자료가 없다', { body: { success: true } }],
    ['통신이 끊겼다', { down: true }],
  ] as [string, Plan][])('미리보기: %s', async (_name, preview) => {
    await same({ replies: [preview] }, async (ui) => {
      await ui.click(ALIM);
      ui.shot('preview');
      await ui.click(OK);
      ui.shot('confirm');
      await ui.click('#foms-wizard-send-cancel');
    });
  });

  it.each([
    ['기록 없이 성공', sent(null)],
    ['거절', { status: 200, body: { success: false, data: { sent: false, last: { error: 'no_phone' }, error: 'no_phone' } } }],
    ['서버 오류', { status: 500, broken: true }],
    ['성공인데 안 나갔다', { body: { success: true, data: { sent: false } } }],
    ['통신이 끊겼다', { down: true }],
  ] as [string, Plan][])('발송: %s', async (_name, reply) => {
    await same({ replies: [good(), reply] }, async (ui) => {
      await ui.click(ALIM);
      await ui.click(OK);
      ui.shot('after');
    });
  });

  it.each([
    ['임시 저장 실패', { flush: 'no' }],
    ['임시 저장 오류', { flush: 'throw' }],
    ['저장할 것이 없다', { flush: 'none' }],
    ['초안 열쇠가 없다', { draftKey: '' }],
  ] as [string, Setup][])('%s', async (_name, setup) => {
    const log = await same(setup, async (ui) => {
      await ui.click(ALIM);
      ui.shot('alim');
      await ui.click('#chan');
      ui.shot('channel');
    });
    expect(count(log, 'fetch')).toBe(0);
  });

  it('모르는 종류와 상관없는 자리', async () => {
    await same({}, async (ui) => {
      await ui.click('#odd');
      ui.shot('odd');
      await ui.click('#foms-wizard-send-status');
      await ui.click(OK);
      document.dispatchEvent(new Event('click'));
    });
  });
});

const openChannel: Step = async (ui) => {
  await ui.call('FomsWizardRegisterWithPush');
  ui.shot('sheet');
};

describe('등록하고 실측 PUSH', () => {
  it('두 번 눌러도 한 번만 등록하고 끝나면 옮긴다', async () => {
    const log = await same({ exitHref: ' /back ', replies: [good(), { body: { success: true } }] }, async (ui) => {
      ui.tell('first', await ui.call('FomsWizardRegisterWithPush'));
      ui.push(OK);
      ui.push(OK);
      await ui.call('FomsWizardRegisterWithPush');
      ui.shot('pushed');
      await ui.wait(1199);
      ui.shot('before');
      await ui.wait(1);
    });
    expect(count(log, 'submit')).toBe(1);
    expect(count(log, 'fetch')).toBe(2);
    expect(log).toContainEqual(['replace', '/back']);
  });

  it('보내는 중에 큰 단추를 다시 불러도 미리보기를 다시 열지 않는다', async () => {
    const log = await same({ replies: [good()] }, async (ui) => {
      void ui.call('FomsWizardRegisterWithPush');
      void ui.call('FomsWizardRegisterWithPush');
      await ui.wait();
    });
    expect(count(log, 'fetch')).toBe(1);
  });

  it.each([
    ['나갈 곳이 안 적혔다', {}, { body: { success: true } }],
    ['거절 글', {}, { body: { success: false, message: '채널 거절' } }],
    ['거절 부호', {}, { body: { success: false, error: 'E1' } }],
    ['답이 깨졌다', {}, { status: 500, broken: true }],
    ['통신이 끊겼다', {}, { down: true }],
    ['빠진 칸', { submit: 'invalid' }, null],
    ['답이 없다', { submit: 'refused' }, null],
    ['등록 중 끊김', { submit: 'down' }, null],
    ['등록할 것이 없다', { submit: 'none' }, null],
  ] as [string, Setup, Plan | null][])('%s', async (_name, setup, reply) => {
    await same({ ...setup, replies: reply ? [good(), reply] : [good()] }, async (ui) => {
      await openChannel(ui);
      await ui.click(OK);
      ui.shot('after');
      await ui.wait(1200);
    });
  });

  it.each([
    ['첨부 수가 없다', good({ files_count: undefined })],
    ['보낸 적이 있는데 지금은 못 보낸다', good({ configured: false, last: { sent_at: '2026-01-02T03:04:05' } })],
  ] as [string, Plan][])('%s', async (_name, preview) => {
    await same({ replies: [preview] }, async (ui) => {
      await openChannel(ui);
    });
  });

  it('거절에 글과 부호가 다 있으면 글을 보여 준다', async () => {
    const log = await same({ replies: [good(), { body: { success: false, message: '채널 거절', error: 'E1' } }] }, async (ui) => {
      await openChannel(ui);
      await ui.click(OK);
      await ui.wait(1);
    });
    expect(JSON.stringify(log)).toContain('채널 거절');
  });

  it('알림톡을 먼저 보낸 뒤 등록에 실패하면 강조를 되돌린다', async () => {
    await same({ submit: 'refused', replies: [good(), sent(), good()] }, async (ui) => {
      await ui.click(ALIM);
      await ui.click(OK);
      await openChannel(ui);
      await ui.click(OK);
      ui.shot('after');
    });
  });

  it('다시 보내는 PUSH 는 변경 사유를 받는다', async () => {
    const log = await same({ replies: [good({ last: { sent_at: '2026-01-02T03:04:05' } }), { body: { success: true } }] }, async (ui) => {
      await openChannel(ui);
      ui.note('   ');
      await ui.click(OK);
      ui.shot('empty');
      ui.note('  날짜 바뀜 ');
      await ui.click(OK);
      await ui.wait(1200);
    });
    expect(JSON.stringify(log)).toContain('change_note');
  });

  it('보낼 수 없으면 주문만 등록하는 단추를 연다', async () => {
    for (const submitOnly of [true, false]) {
      await same({ submitOnly, replies: [good({ configured: false }), { down: true }] }, async (ui) => {
        await openChannel(ui);
        await ui.click(OK);
        await ui.click(ONLY);
        ui.shot('only');
        await ui.click('#chan');
      });
    }
  });

  it('화면을 갈아 끼우고 다시 시작해도 한 번만 듣는다', async () => {
    const log = await same({ replies: [good(), good()] }, async (ui) => {
      await ui.click(ALIM);
      await ui.again();
      await ui.click(ALIM);
      ui.tell('label', [await ui.call('FomsWizardSendReasonLabel', 'no_phone'), await ui.call('FomsWizardSendReasonLabel', '')]);
    });
    expect(count(log, 'fetch')).toBe(2);
  });

  it('문서를 읽는 중이면 다 읽은 뒤에 묶는다', async () => {
    const real = vi.fn();
    for (const kind of ['old', 'new'] as Kind[]) {
      vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
      const log = await run(kind, {}, async (ui) => {
        ui.tell('early', await ui.click('#backdrop'));
        document.dispatchEvent(new Event('DOMContentLoaded'));
        ui.tell('late', await ui.click('#backdrop'));
      });
      real(log.filter((entry) => entry[0] === 'tell'));
    }
    expect(real.mock.calls[1]).toEqual(real.mock.calls[0]);
    expect(real.mock.calls[0]![0]).toEqual([['tell', 'early', false], ['tell', 'late', true]]);
  });
});
