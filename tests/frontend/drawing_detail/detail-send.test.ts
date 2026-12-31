/** 작업실 상세의 도면 전달. 옛 화면과 새 화면이 같은 것을 묻고, 올리고, 보내는지 본다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { delayed, json, page } from '../support/server';
import { BUNDLE } from './card-screen';
import { hung } from './document';
import { type DetailScreen, type Drawing, type Page, sameDetail, typed, uploaded, type Uploading } from './detail-screen';
import { planned } from './transfer-screen';

const GO = '#btn-submit-transfer';
const URL_OF_TRANSFER = '/api/orders/77/transfer-drawing';
const attachment = (name: string): object => ({ storage_key: `k/${name}`, filename: `서버 ${name}`, view_url: `/v/${name}`, download_url: `/d/${name}` });
const stored = (name: string): Uploading => uploaded({ success: true, attachment: attachment(name) });
const session = (name: string): ReturnType<typeof json> => json({ success: true, upload_url: `https://store.test/${name}`, key: `k/${name}` });

const opened = <T>(scene: (screen: DetailScreen) => Promise<T>, given: Page = {}): Promise<T> => sameDetail(async (screen) => {
  await screen.open(given);
  return scene(screen);
});

/** 전달에 실어 보낸 글. */
function payload(screen: DetailScreen): Record<string, unknown> {
  const body = (screen.sent().filter(([url]) => url === URL_OF_TRANSFER).pop()?.[1] as RequestInit | undefined)?.body;
  return JSON.parse(String(body ?? '{}')) as Record<string, unknown>;
}

/** 대기 도면 하나를 정해진 모드로 보내며 무엇을 묻는지 본다. */
async function asked(given: Page, mode: string, ...places: number[]): Promise<string> {
  const said = await opened(async (screen) => {
    screen.agrees = false;
    await screen.mode(mode);
    await screen.pick(...places);
    await screen.press(GO);
    return [...screen.said(), screen.toast(), document.querySelector('[data-dc-msg]')?.textContent];
  }, { pending: ['s1'], ...given });
  return String(said.find(Boolean));
}

describe('보내기 전에 묻는 글', () => {
  it.each<[string, Page, string, number[], string]>([
    ['추가', {}, 'APPEND', [], '도면 1장을 전달합니다. 진행할까요?'],
    ['고객 확인 전의 전체 교체', {}, 'REPLACE_ALL', [1], '이전 도면 2장은 빠지고 새 도면 1장이 최신 도면으로 교체됩니다. 진행할까요?'],
    ['그 밖의 전체 교체', { status: 'RETURNED' }, 'REPLACE_ALL', [1], '기존 도면 2개를 전부 삭제하고 새 도면 1장으로 교체합니다. 진행할까요?'],
    ['기존 유지', {}, 'KEEP', [], '지금 도면 2장을 그대로 최종 도면으로 올립니다. 진행할까요?'],
    ['모두 교체', { pending: ['s1', 's2'] }, 'REPLACE', [1, 2], '1번 · 2번 도면을 새 도면으로 교체합니다. 진행할까요?'],
    ['교체하면서 더하기', { pending: ['s1', 's2', 's3'] }, 'REPLACE', [2, 1, 3], '1번 · 2번 도면을 새 도면으로 교체하고 1장을 새로 더합니다. 진행할까요?'],
    ['같은 시트로 저절로 교체', { drawings: [{ key: 'k/w', sheet_id: 's1' }] }, 'REPLACE', [], '1번 도면을 새 도면으로 교체합니다. 진행할까요?'],
    ['고르지 않은 교체', {}, 'REPLACE', [], '아직 확인하지 않은 도면이 있습니다. 두 도면을 견줘 봐 주세요.'],
    ['고르지 않은 전체 교체', {}, 'REPLACE_ALL', [], '아직 확인하지 않은 도면이 있습니다. 두 도면을 견줘 봐 주세요.'],
    ['도면이 없는 교체', { drawings: [] }, 'REPLACE', [], '도면 1장을 새로 더합니다. 진행할까요?'],
    ['보낼 것이 없음', { pending: [] }, 'APPEND', [], '전달할 도면이 없습니다. 저장된 대기 도면을 선택하거나 파일을 추가해주세요.'],
    ['모드를 고르지 않음', {}, '', [], '전달 모드를 골라 주세요.'],
  ])('%s', async (_name, given, mode, places, text) => {
    expect(await asked(given, mode, ...places)).toBe(text);
  });

  it('바뀌지 않고 남는 도면을 알린다', async () => {
    const text = await asked({}, 'REPLACE', 2);
    expect(text).toContain('2번 도면을 새 도면으로 교체합니다.\n\n1번 도면(거실.png)은 바뀌지 않고');
  });

  it('남는 도면이 많으면 둘만 적고, 마법사 도면과 자리가 없는 도면은 세지 않는다', async () => {
    const names = (...list: string[]): Drawing[] => list.map((name) => ({ key: `k/${name}`, filename: name }));
    const drawings: Drawing[] = [...names('가', '나'), { key: 'k/w', filename: '마법사', sheet_id: 's9' }, { filename: '자리 없음' }, ...names(' ', '다', '라')];
    expect(await asked({ drawings }, 'REPLACE', 1)).toContain('2번 · 5번 · 6번 · 7번 도면(나, 다 외 1장)은');
    expect(await asked({ drawings: [{ key: 'a' }, { key: 'b' }] }, 'REPLACE', 1)).toContain('2번 도면은 바뀌지');
  });

  it('생산 · 시공 단계면 되돌릴 수 없다고 덧붙인다', async () => {
    expect(await asked({ isHotfix: true }, 'APPEND')).toContain('전달 취소로 되돌릴 수 없습니다.');
    expect(await asked({ isHotfix: true }, 'REPLACE', 1)).toContain('되돌릴 수 없습니다.\n\n2번 도면');
  });
});

describe('보내기', () => {
  it('대기 도면을 보내고 화면을 다시 연다', async () => {
    const { body, went, isWaiting } = await opened(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      screen.write('transfer', '  두 장  ');
      await screen.press(GO);
      const isWaiting = need<HTMLButtonElement>(document, GO).disabled;
      await screen.press(GO);
      late.send(json({ success: true, message: '보냈습니다' }));
      await screen.later(2600);
      return { body: payload(screen), went: screen.went(), isWaiting };
    }, { pending: ['s1', 's2'] });
    expect(body).toMatchObject({ note: '두 장', mode: 'APPEND', pending_sheet_ids: ['s1', 's2'], is_retransfer: false, files: [] });
    expect(went).toHaveLength(1);
    expect(isWaiting).toBe(true);
  });

  it.each<[string, string, object]>([
    ['KEEP', 'TRANSFERRED', { mode: 'APPEND', keep_current: true, is_retransfer: false, pending_sheet_ids: null }],
    ['REPLACE', 'TRANSFERRED', { mode: 'REPLACE', sheet_targets: { s1: 'k/d1.png' }, is_retransfer: true }],
    ['REPLACE_ALL', 'TRANSFERRED', { mode: 'REPLACE_ALL', sheet_targets: { s1: 'k/d1.png' }, is_retransfer: true }],
    ['APPEND', 'RETURNED', { mode: 'APPEND', is_retransfer: true }],
  ])('%s 로 보낸다(%s)', async (mode, status, body) => {
    const sent = await opened(async (screen) => {
      await screen.mode(mode);
      if (mode.startsWith('REPLACE')) await screen.pick(1);
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      return payload(screen);
    }, { status, pending: ['s1'] });
    expect(sent).toMatchObject(body);
    expect(sent).not.toHaveProperty('replace_target_keys');
  });

  it.each(['KEEP', 'REPLACE_ALL'])('파일과 바꿀 도면을 고른 뒤 %s 로 바꾸면 그 모드에 맞는 것만 보낸다', async (mode) => {
    const { body, uploads } = await opened(async (screen) => {
      await screen.choose('transfer', '새.png');
      await screen.mode('REPLACE');
      await screen.pick(1);
      await screen.mode(mode);
      if (mode !== 'KEEP') await screen.pick(2);
      screen.uploads.push(stored('새.png'));
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      return { body: payload(screen), uploads: screen.count('올린다') };
    });
    expect(body.files).toEqual(mode === 'KEEP' ? [] : [expect.objectContaining({ key: 'k/새.png', replace_of: 'k/d2.pdf' })]);
    expect(uploads).toBe(mode === 'KEEP' ? 0 : 1);
  });

  it.each([[true, 2, ['pen:k'], 1], [false, 1, [], 0]])('펜으로 적은 도면이 빠지면 묻는다. 보내겠다고 답하면 %s', async (agrees, count, acked, moved) => {
    const lost = { code: 'PEN_FINAL_LOST', warnings: [{ no: 1, ident: 'pen:k', text: '1번 도면은 펜으로 적었습니다.' }] };
    const seen = await opened(async (screen) => {
      await screen.load(screen.side, 'drawing/pen-final-ask');
      screen.replies.push(json({ success: false, message: '1번', data: lost }, 409), json({ success: true }));
      const had = window.confirm;
      window.confirm = (text) => { const answer = had(text); return String(text).includes('그래도 보낼까요?') ? agrees : answer; };
      await screen.press(GO);
      window.confirm = had;
      return { said: screen.said().pop(), sent: screen.sent().length, acked: payload(screen).ack_worked, moved: screen.went().length, toast: screen.toast() };
    }, { pending: ['s1'] });
    expect(seen).toMatchObject({ said: '1번 도면은 펜으로 적었습니다.\n\n그래도 보낼까요?', sent: count, acked, moved });
    if (!agrees) expect(seen.toast).toBe('');
  });

  it('거절당하거나 끊기면 알리고 다시 누를 수 있다', async () => {
    const { count, isOff } = await opened(async (screen) => {
      screen.replies.push(json({ success: false, message: '이미 보냈습니다' }), json({ success: false }), json({ success: false, message: BUNDLE }), page(502));
      for (let times = 0; times < 5; times += 1) await screen.press(GO);
      return { count: screen.sent().length, isOff: need<HTMLButtonElement>(document, GO).disabled };
    }, { pending: ['s1'] });
    expect(count).toBe(5);
    expect(isOff).toBe(false);
  });

  it('보내는 사이 다른 주문으로 갔다 와도 옛 화면과 같다', async () => {
    const { isOff, went } = await opened(async (screen) => {
      const [first, second] = [delayed(), delayed()];
      screen.replies.push(first.reply, second.reply);
      await screen.press(GO);
      await screen.open({ order: 88, pending: ['s8'] });
      await screen.press(GO);
      first.send(json({ success: false, message: '늦은 거절' }));
      await screen.later(100);
      const isOff = need<HTMLButtonElement>(document, GO).disabled;
      second.send(json({ success: true }));
      await screen.later(100);
      return { isOff, went: screen.went() };
    }, { pending: ['s1'] });
    expect(isOff).toBe(true);
    expect(String(went)).toContain('88');
  });

  it('전달 칸이 없는 화면에서도 옛 화면과 같다', async () => {
    await opened(async (screen) => {
      need(document, '#dw-transfer-mode').remove();
      need(document, '#dw-transfer-note').remove();
      need(document, '#dw-transfer-files').remove();
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
    }, { pending: ['s1'] });
  });
});

describe('제품 · 옵션 · 공장', () => {
  it('저마다 막고, 고른 것을 함께 보낸다', async () => {
    const body = await opened(async (screen) => {
      let [knows, review] = [false, { ok: false, error: '옵션을 확인해 주세요.' } as object];
      hung.FomsItemLink = {
        check: () => { screen.log.push(['제품을 살핀다']); return knows; },
        links: () => ({ 'k/d1.png': ['붙박이장'] }),
      };
      hung.FomsPartnerOptionReview = { collect: () => review };
      await screen.choose('transfer', '새.png');
      await screen.press(GO);
      review = { ok: true, data: { 손잡이: '있음' } };
      await screen.press(GO);
      knows = true;
      screen.uploads.push(stored('새.png'));
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      return payload(screen);
    });
    expect(body).toMatchObject({ item_links: { 'k/d1.png': ['붙박이장'] }, partner_options: { 손잡이: '있음' } });
    expect(body).not.toHaveProperty('sheet_factories');
  });

  it('생산 · 시공 단계의 창이 묻고 보낸다', async () => {
    const { bodies, said } = await opened(async (screen) => {
      let [refused, verdict, answer] = ['메모를 적어 주세요.', { ok: false } as object, { success: false, cancelled: true } as object];
      let factories: unknown[] = [];
      const bodies: Record<string, unknown>[] = [];
      hung.FomsWorkbenchFix = {
        active: () => true,
        check: (note: string) => { screen.log.push(['살핀다', note]); return refused; },
        confirmSend: async (...args: string[]) => { screen.log.push(['창에서 묻는다', ...args]); return verdict; },
        send: async (url: string, body: Record<string, unknown>) => { screen.log.push(['창이 보낸다', url, JSON.stringify(body)]); bodies.push(body); return answer; },
      };
      hung.FomsHotfixFactory = { collect: (modal: Element, created: object[], files: File[]) => { screen.log.push(['공장', modal.id, created, files.length]); return factories; } };
      await screen.mode('REPLACE');
      await screen.press(GO);
      refused = '';
      await screen.press(GO);
      await screen.choose('transfer', '새.png');
      await screen.press(GO);
      await screen.pick(2);
      await screen.press(GO);
      verdict = { ok: true, ack: { idents: ['sheet:s1'], orderMade: true } };
      screen.uploads.push(stored('새.png'), stored('새.png'));
      await screen.press(GO);
      [answer, factories] = [{ success: true }, ['공장']];
      await screen.press(GO);
      return { bodies, said: (screen.log as unknown[][]).find(([what]) => what === '창에서 묻는다') };
    }, { isHotfix: true });
    expect(bodies[1]).toMatchObject({ ack_worked: ['sheet:s1'], ack_order_made: true, sheet_factories: ['공장'], files: [{ key: 'k/새.png', replace_of: 'k/d2.pdf' }] });
    expect(bodies[0]).not.toHaveProperty('sheet_factories');
    expect(said?.[1]).toContain('1번 도면(거실.png)은 바뀌지 않고');
  });

  it('쉬는 창은 끼어들지 않는다', async () => {
    const said = await opened(async (screen) => {
      hung.FomsWorkbenchFix = { active: () => false };
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      return screen.said();
    }, { pending: ['s1'] });
    expect(said).toHaveLength(1);
  });

  it('진짜 창과 맞물려도 모드를 바꿀 때 보이는 칸이 같다', async () => {
    await opened(async (screen) => {
      await screen.run('drawing/drawing-fix-send', 'drawing/workbench-transfer-fix');
      screen.replies.push(planned({}), planned({}), planned({}), planned({}));
      await screen.fire('#dwTransferModal', 'show.bs.modal');
      await screen.later(400);
      await screen.mode('REPLACE');
      await screen.later(400);
      await screen.choose('transfer', '새.png');
      await screen.later(400);
      await screen.mode('APPEND');
      await screen.later(400);
    }, { isHotfix: true });
  });
});

describe('도면 올리기', () => {
  it('서버를 거쳐 여럿을 올리고, 답에 없는 값은 채운다', async () => {
    const files = await opened(async (screen) => {
      await screen.choose('transfer', '가.png', '나.pdf', '다.png');
      screen.write('transfer', '메모');
      screen.uploads.push(uploaded({ success: true, attachment: { ...attachment('가.png'), filename: '가.png' } }),
        uploaded({ success: true, attachment: { storage_key: 'k/나' } }), uploaded({ success: true, attachment: {} }));
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      return payload(screen).files;
    });
    expect(files).toEqual([
      { key: 'k/가.png', filename: '가.png', view_url: '/v/가.png', download_url: '/d/가.png', replace_of: 'NEW' },
      { key: 'k/나', filename: '나.pdf', view_url: '/api/files/view/k/나', download_url: '/api/files/download/k/나', replace_of: 'NEW' },
    ]);
  });

  it('빠진 파일이 있어 짝을 알 수 없으면 보내지 않는다', async () => {
    const { toast, count } = await opened(async (screen) => {
      await screen.choose('transfer', '가.png', '나.png');
      screen.uploads.push(stored('가.png'), uploaded({ success: true, attachment: {} }));
      await screen.press(GO);
      return { toast: screen.toast(), count: screen.sent().length };
    });
    expect(toast).toBe('올리지 못한 도면이 있습니다. 그 파일을 빼고 다시 올려 주세요.');
    expect(count).toBe(0);
  });

  it.each<[string, Uploading, string]>([
    ['오류 번호', [500, '{}'], '가.png 업로드 실패: HTTP 500'],
    ['이상한 번호', [199, '{"success":true}'], '가.png 업로드 실패: HTTP 199'],
    ['옮겨 간 번호', [300, '{"success":true}'], '가.png 업로드 실패: HTTP 300'],
    ['읽지 못할 답', [200, '<html>'], '가.png 응답 파싱 실패'],
    ['빈 답', [200, 'null'], '가.png 응답 파싱 실패'],
    ['거절', uploaded({ success: false, message: '너무 큽니다' }), '가.png 업로드 실패: 너무 큽니다'],
    ['다른 칸의 까닭', uploaded({ success: false, error: '막혔습니다' }), '가.png 업로드 실패: 막혔습니다'],
    ['까닭 없는 거절', uploaded({ success: false }), '가.png 업로드 실패: 알 수 없는 오류'],
    ['끊김', 'error', '가.png 업로드 중 네트워크 오류'],
    ['오래 걸림', 'timeout', '가.png 업로드 시간 초과(5분)'],
  ])('%s 이면 보내지 않고 알린다', async (_name, reply, text) => {
    const { toast, count } = await opened(async (screen) => {
      await screen.choose('transfer', '가.png');
      screen.uploads.push(reply);
      await screen.press(GO);
      return { toast: screen.toast(), count: screen.sent().length };
    });
    expect(toast).toBe(text);
    expect(count).toBe(0);
  });

  it('저장소에 바로 올린다', async () => {
    const { urls, body } = await opened(async (screen) => {
      screen.setFiles('transfer', [typed('가.png'), typed('종류 없음')]);
      screen.replies.push(session('가'), session('나'), json({}), json({}), json({ success: true, attachment: attachment('가') }),
        json({ success: true, attachment: { storage_key: 'k/나' } }), json({ success: true }));
      await screen.press(GO);
      return { urls: screen.sent().map(([url]) => url), body: payload(screen) };
    }, { direct: true });
    expect(urls).toHaveLength(7);
    expect(body.files).toHaveLength(2);
  });

  it.each<[string, (ReturnType<typeof json>)[]]>([
    ['자리를 주지 않으면', [json({ success: false })]],
    ['주소가 없으면', [json({ success: true })]],
    ['오류 번호면', [json({ success: true, upload_url: 'https://store.test/가' }, 500)]],
    ['끊기면', []],
    ['저장소가 거절하면', [session('가'), json({}, 403)]],
  ])('%s 서버를 거쳐 올린다', async (_name, replies) => {
    const count = await opened(async (screen) => {
      await screen.choose('transfer', '가.png');
      screen.replies.push(...replies);
      screen.uploads.push(stored('가.png'));
      await screen.press(GO);
      return screen.count('올린다');
    }, { direct: true });
    expect(count).toBe(1);
  });

  it('바로 올린 뒤 적지 못하거나 자리의 답을 읽지 못하면 멈춘다', async () => {
    const count = await opened(async (screen) => {
      await screen.choose('transfer', '가.png');
      for (const last of [json({ success: false, message: '없는 파일' }), json({ success: false }), json({ success: true }), page(500)]) {
        screen.replies.push(session('가'), json({}), last);
        await screen.press(GO);
      }
      screen.replies.push(page(500));
      await screen.press(GO);
      return screen.count('올린다');
    }, { direct: true });
    expect(count).toBe(0);
  });

  it('줄이거나 줄 세우는 스크립트가 없어도 옛 화면과 같다', async () => {
    const files = await opened(async (screen) => {
      await screen.choose('transfer', '가.png');
      delete hung.fomsPrepareUploadFiles;
      delete hung.fomsGetUploadQueuePolicy;
      screen.uploads.push(stored('가.png'));
      screen.replies.push(json({ success: false }), json({ success: true }));
      await screen.press(GO);
      delete hung.fomsRunLimitedQueue;
      await screen.press(GO);
      return payload(screen).files;
    });
    expect(files).toEqual([]);
  });
});
