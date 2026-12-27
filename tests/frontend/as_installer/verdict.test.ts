/** 완결 · 미결을 정하는 창. 보내는 것과 알리는 글이 옛 스크립트와 같은지 본다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { BOARD, boardOf, both, DETAIL, detailHtml, htmlPage, openAs, quiet, row, VERDICT } from './as-screen';
import type { AsScreen } from './as-screen';

const TODAY = boardOf([row()]);
const CACHE = '받아 둔 화면 버리기 /erp/as';
const AGAIN = 'GET /api/as/installer-board?view=date&state=open&week=2026-12-13 same-origin {"Accept":"application/json"}';
const SAVED = '알림 success 완결로 저장했습니다.';

const photo = (name: string): File => new File(['x'], name, { type: 'image/jpeg' });
const movie = (name: string): File => new File(['x'], name, { type: 'video/mp4' });

async function openSheet(screen: AsScreen, kind = 'ok'): Promise<void> {
  await screen.press('[data-asi-open]');
  await screen.press(`[data-asi-verdict="${kind}"]`);
}

function write(screen: AsScreen, text: string): void {
  need<HTMLTextAreaElement>(screen.root, '[data-v-text]').value = text;
}

async function add(screen: AsScreen, ...files: File[]): Promise<void> {
  const input = need<HTMLInputElement>(screen.root, '[data-v-file]');
  Object.defineProperty(input, 'files', { value: files, configurable: true });
  input.dispatchEvent(new Event('change', { bubbles: true }));
  await quiet();
  screen.note();
}

/** 판정을 보낸 요청의 본문. */
const sent = (screen: AsScreen) => screen.server.sentTo(VERDICT).map(({ body }) => body as { text: string; idempotency_key: string });
const keys = (screen: AsScreen) => sent(screen).map((body) => body.idempotency_key);
const sheetOf = (screen: AsScreen) => need(screen.root, '[data-asi-vsheet]');
const save = (screen: AsScreen) => screen.press('[data-v-save]');

describe('창 열기', () => {
  it('완결과 미결의 글이 다르다', async () => {
    const { root } = await both(TODAY, async (screen) => {
      screen.server.on(DETAIL, () => htmlPage(detailHtml({ name: '이영희', round: 2 })));
      await openSheet(screen);
      expect(textOf(screen.root, '[data-v-title]')).toBe('이영희 님 2회차 AS 를 완결로 정할까요?');
      await screen.press('[data-v-cancel]');
      await screen.press('[data-asi-verdict="ng"]');
    });
    expect(textOf(root, '[data-v-title]')).toBe('이영희 님 2회차 AS 를 미결로 정할까요?');
    expect(textOf(root, '[data-v-sub]')).toBe('다시 가야 하는 AS 입니다. 3회차가 열리고, 사무실이 방문 날짜를 잡습니다.');
    expect(textOf(root, '[data-v-save]')).toBe('미결 저장');
    expect(need(root, '[data-v-save]').className).toBe('vsave ng');
  });

  it('취소나 바깥을 누르면 닫고, 적던 글과 사진은 버린다', async () => {
    const { root, did } = await both(TODAY, async (screen) => {
      await openSheet(screen);
      write(screen, '적던 글');
      await add(screen, photo('앞.jpg'));
      await screen.press('.asi-vbox h3');
      expect(sheetOf(screen).hidden).toBe(false);
      await screen.press('[data-asi-vsheet]');
      expect(sheetOf(screen).hidden).toBe(true);
      await screen.press('[data-asi-verdict="ok"]');
    });
    expect(need<HTMLTextAreaElement>(root, '[data-v-text]').value).toBe('');
    expect(textsOf(root, '.vthumb')).toEqual([]);
    expect(did.slice(1)).toEqual(['미리보기 앞.jpg', '미리보기 버리기 blob:1']);
  });

  it('사진을 더하고 빼면 미리보기를 다시 그린다. 영상은 차례로 적는다', async () => {
    const { root } = await both(TODAY, async (screen) => {
      await openSheet(screen);
      await add(screen, photo('하나.jpg'), movie('둘.mp4'));
      await add(screen, photo('셋.jpg'));
      expect(textsOf(screen.root, '.vthumb')).toEqual(['×', '영상 2×', '×']);
      await screen.press('[data-v-drop="0"]');
    });
    expect(textsOf(root, '.vthumb')).toEqual(['영상 1×', '×']);
  });

  it('사진 단추는 앨범에서도 고를 수 있게 카메라 표시를 떼고 고르는 창을 연다', async () => {
    for (const noPhotoScripts of [false, true]) {
      const { did } = await both(TODAY, async (screen) => {
        await openSheet(screen);
        const input = need(screen.root, '[data-v-file]');
        input.setAttribute('capture', 'environment');
        input.addEventListener('click', () => screen.log.push(`고르는 창 ${input.hasAttribute('capture')}`));
        await screen.press('[data-v-photo]');
      }, { noPhotoScripts });
      expect(did.slice(1)).toEqual(noPhotoScripts ? ['고르는 창 false'] : ['사진 칸 준비', '고르는 창 false']);
    }
  });
});

describe('저장', () => {
  it('저장하면 상세까지 닫고 목록을 다시 읽는다', async () => {
    const screen = await both(TODAY, async (now) => {
      await openSheet(now);
      write(now, '  문 맞춤  ');
      now.server.on(BOARD, () => json({ success: true, data: boardOf([]) }));
      await save(now);
    });
    expect(screen.did.slice(1)).toEqual([
      'POST /api/orders/7/as/installer-verdict same-origin {"Content-Type":"application/json","Accept":"application/json"} '
        + `{"verdict":"resolved","text":"문 맞춤","round":1,"idempotency_key":"asv-7-${Date.now()}-1"}`,
      CACHE, AGAIN, SAVED,
    ]);
    expect(sheetOf(screen).hidden).toBe(true);
    expect(need(screen.root, '[data-asi-detail]').hidden).toBe(true);
    expect(textsOf(screen.root, '.asi-mrow')).toEqual([]);
  });

  it('미결은 미결로 보내고 알린다', async () => {
    const screen = await both(TODAY, async (now) => {
      await openSheet(now, 'ng');
      await save(now);
    });
    expect(sent(screen)[0]).toMatchObject({ verdict: 'unresolved', text: '', round: 1 });
    expect(screen.did[screen.did.length - 1]).toBe('알림 success 미결로 저장했습니다.');
  });

  it('보내는 동안에는 또 눌러도 한 번만 가고, 창도 닫히지 않는다', async () => {
    const screen = await both(TODAY, async (now) => {
      const late = delayed();
      now.server.on(VERDICT, () => late.reply);
      await openSheet(now);
      need(now.root, '[data-v-save]').click();
      need<HTMLButtonElement>(now.root, '[data-v-save]').disabled = false;
      await save(now);
      await now.press('[data-v-cancel]');
      await now.press('[data-asi-vsheet]');
      expect(sheetOf(now).hidden).toBe(false);
      late.send(json({ success: true, data: { log_id: 31 } }));
      await quiet();
      now.note();
    });
    expect(sent(screen)).toHaveLength(1);
    expect(sheetOf(screen).hidden).toBe(true);
  });

  it('거절당하면 까닭을 알리고 창을 둔다', async () => {
    const lost = '저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
    const cases = [
      { answer: json({ success: false, error: '글이 너무 깁니다.' }, 400), text: '글이 너무 깁니다.' },
      { answer: json({ success: false, message: '내 AS 가 아닙니다.' }, 403), text: '내 AS 가 아닙니다.' },
      { answer: json({ success: false }, 500), text: lost },
      { answer: json({ error: '모르는 답' }, 500), text: lost },
      { answer: page(500), text: lost },
      { answer: page(200), text: lost },
      { answer: cut, text: '인터넷 연결을 확인해 주세요.' },
    ];
    for (const { answer, text } of cases) {
      const screen = await both(TODAY, async (now) => {
        now.server.on(VERDICT, () => answer);
        await openSheet(now);
        write(now, '문 맞춤');
        await save(now);
      });
      expect(screen.did.slice(2)).toEqual([`알림 error ${text}`]);
      expect(sheetOf(screen).hidden).toBe(false);
      expect(need<HTMLButtonElement>(screen.root, '[data-v-save]').disabled).toBe(false);
    }
  });

  it('까닭이 묶음으로 와도 글을 꺼내 알린다', async () => {
    const screen = await openAs('new', TODAY);
    screen.server.on(VERDICT, () => json({ success: false, error: { code: 'X', message: '권한이 없습니다.' } }, 403));
    await openSheet(screen);
    await save(screen);
    expect(screen.did[2]).toBe('알림 error 권한이 없습니다.');
  });

  it('다른 사람이 먼저 정했으면 창과 상세를 닫고 목록을 다시 읽는다', async () => {
    const screen = await both(TODAY, async (now) => {
      now.server.on(VERDICT, () => json({ success: false, error: '이미 정한 AS 입니다.' }, 409));
      await openSheet(now);
      await save(now);
    });
    expect(screen.did.slice(2)).toEqual(['알림 error 이미 정한 AS 입니다.', CACHE, AGAIN]);
    expect(sheetOf(screen).hidden).toBe(true);
    expect(need(screen.root, '[data-asi-detail]').hidden).toBe(true);
  });

  it('같은 글을 다시 보내면 같은 열쇠, 글을 고치거나 창을 새로 열면 새 열쇠다', async () => {
    const screen = await both(TODAY, async (now) => {
      now.server.on(VERDICT, () => cut);
      await openSheet(now);
      write(now, '문 맞춤');
      await save(now);
      vi.setSystemTime(Date.now() + 5000);
      await save(now);
      write(now, '문 맞춤 끝');
      await save(now);
      await now.press('[data-v-cancel]');
      await now.press('[data-asi-verdict="ok"]');
      write(now, '문 맞춤 끝');
      await save(now);
    });
    const made = keys(screen);
    expect(made[1]).toBe(made[0]);
    expect(new Set(made).size).toBe(3);
    expect(made.map((key) => key.split('-')[3])).toEqual(['1', '1', '2', '3']);
  });

  it('받아 둔 목록을 버리다 멈춰도 목록은 다시 읽는다', async () => {
    const screen = await both(TODAY, async (now) => {
      vi.stubGlobal('FOMS_ERP_SHELL', { invalidateFragmentCache: () => { throw new Error('못 버림'); } });
      await openSheet(now);
      await save(now);
    });
    expect(screen.did.slice(2)).toEqual([AGAIN, SAVED]);
    expect(screen.errors).toEqual(['받아 둔 AS 목록을 버리지 못했습니다.']);
  });
});

describe('사진', () => {
  it('저장한 기록에 사진을 붙인다', async () => {
    const screen = await both(TODAY, async (now) => {
      await openSheet(now);
      await add(now, photo('하나.jpg'), movie('둘.mp4'));
      await save(now);
    });
    const options = { orderId: '7', folder: 'orders/7/attachments', category: 'as', asLogId: 31, sortOrders: [0, 1], useDirectUpload: true };
    const line = screen.did.find((text) => text.startsWith('사진 올리기')) ?? '';
    expect(line).toContain('하나.jpg,둘.mp4');
    expect(JSON.parse(line.slice(line.indexOf('{')))).toEqual(options);
    expect(screen.did[screen.did.length - 1]).toBe(SAVED);
  });

  it('못 올린 사진만 남겨 다시 올린다. 판정은 다시 보내지 않는다', async () => {
    const screen = await both(TODAY, async (now) => {
      await openSheet(now);
      await add(now, photo('하나.jpg'), photo('둘.jpg'), photo('셋.jpg'));
      now.uploads = (name) => name === '둘.jpg';
      await save(now);
      expect(textOf(now.root, '[data-v-save]')).toBe('사진 다시 올리기');
      expect(textsOf(now.root, '.vthumb')).toHaveLength(2);
      expect(need<HTMLTextAreaElement>(now.root, '[data-v-text]').disabled).toBe(true);
      now.uploads = () => true;
      await save(now);
    });
    expect(sent(screen)).toHaveLength(1);
    expect(screen.did).toContain('알림 error 완결로 저장했습니다. 사진 2장은 올리지 못했습니다. [사진 다시 올리기]를 눌러 주세요.');
    expect(screen.did.filter((line) => line.startsWith('사진 올리기')).map((line) => line.split(' ')[2])).toEqual(['하나.jpg,둘.jpg,셋.jpg', '하나.jpg,셋.jpg']);
    expect(screen.did[screen.did.length - 1]).toBe(SAVED);
  });

  it('사진이 남은 채 취소하면 저장된 것이므로 상세를 닫고 목록을 다시 읽는다', async () => {
    const screen = await both(TODAY, async (now) => {
      now.uploads = () => false;
      await openSheet(now);
      await add(now, photo('하나.jpg'));
      await save(now);
      await now.press('[data-v-cancel]');
    });
    expect(screen.did.slice(-2)).toEqual([CACHE, AGAIN]);
    expect(need(screen.root, '[data-asi-detail]').hidden).toBe(true);
  });

  it('올리다 멈추면 올린 것은 빼고 남긴다', async () => {
    const screen = await both(TODAY, async (now) => {
      now.uploads = (name) => name === '하나.jpg';
      now.uploadBreaks = true;
      await openSheet(now);
      await add(now, photo('하나.jpg'), photo('둘.jpg'));
      await save(now);
    });
    expect(textsOf(screen.root, '.vthumb')).toHaveLength(1);
    expect(screen.errors).toEqual(['AS 완료 사진을 올리다 멈췄습니다.']);
  });

  it('기록 번호가 없거나 올리는 스크립트가 없으면 모두 남긴다', async () => {
    for (const noPhotoScripts of [false, true]) {
      const screen = await both(TODAY, async (now) => {
        now.server.on(VERDICT, () => json({ success: true, data: noPhotoScripts ? { log_id: 31 } : null }));
        await openSheet(now);
        await add(now, photo('하나.jpg'), photo('둘.jpg'));
        await save(now);
      }, { noPhotoScripts });
      expect(textsOf(screen.root, '.vthumb')).toHaveLength(2);
      expect(screen.did.some((line) => line.startsWith('사진 올리기'))).toBe(false);
    }
  });
});

describe('화면을 나갔다 올 때', () => {
  it('보내는 사이 나갔다 오면 새 화면이 목록을 다시 읽는다', async () => {
    const screen = await both(TODAY, async (now) => {
      const late = delayed();
      now.server.on(VERDICT, () => late.reply);
      await openSheet(now);
      await save(now);
      await now.reopen();
      now.server.on(BOARD, () => json({ success: true, data: boardOf([]) }));
      late.send(json({ success: true, data: { log_id: 31 } }));
      await quiet();
      now.note();
    });
    expect(screen.did.slice(2)).toEqual([CACHE, AGAIN, SAVED]);
    expect(textsOf(screen.root, '.asi-mrow')).toEqual([]);
  });

  it('새 화면의 스크립트가 아직 돌기 전에 저장이 끝나면, 시작하자마자 목록을 읽는다', async () => {
    const screen = await openAs('new', TODAY);
    const late = delayed();
    screen.server.on(VERDICT, () => late.reply);
    await openSheet(screen);
    await save(screen);
    screen.leave();
    screen.server.on(BOARD, () => json({ success: true, data: boardOf([]) }));
    late.send(json({ success: true, data: { log_id: 31 } }));
    await quiet();
    expect(screen.did.slice(2)).toEqual([CACHE, SAVED]);
    await screen.runScripts();
    expect(screen.did.slice(4)).toEqual([AGAIN]);
    expect(textsOf(screen.root, '.asi-mrow')).toEqual([]);
  });

  it('나갔다 와서 다른 창을 열면 요청 열쇠의 번호가 이어진다', async () => {
    const screen = await both(TODAY, async (now) => {
      now.server.on(VERDICT, () => cut);
      await openSheet(now);
      await save(now);
      await now.reopen();
      await openSheet(now);
      await save(now);
    });
    expect(keys(screen).map((key) => key.split('-')[3])).toEqual(['1', '2']);
  });

  it('보내는 사이 나갔다 와서 다른 창을 열어도 옛 화면과 같다', async () => {
    for (const status of [200, 400, 409]) {
      await both(TODAY, async (now) => {
        const late = delayed();
        now.server.on(VERDICT, () => late.reply);
        await openSheet(now);
        await add(now, photo('하나.jpg'));
        now.uploads = () => status !== 200;
        await save(now);
        await now.reopen();
        await openSheet(now, 'ng');
        await add(now, photo('둘.jpg'), photo('셋.jpg'));
        late.send(json(status === 200 ? { success: true, data: { log_id: 31 } } : { success: false, error: '안 됩니다.' }, status));
        await quiet();
        now.note();
      });
    }
  });

  it('보내는 사이 나갔다 와서 창을 열었다 닫아도, 사진을 못 올렸다고 알린다', async () => {
    const screen = await openAs('new', TODAY);
    const late = delayed();
    screen.server.on(VERDICT, () => late.reply);
    screen.uploads = () => false;
    await openSheet(screen);
    await add(screen, photo('하나.jpg'));
    await save(screen);
    await screen.reopen();
    await openSheet(screen);
    await screen.press('[data-v-cancel]');
    late.send(json({ success: true, data: { log_id: 31 } }));
    await quiet();
    expect(screen.did[screen.did.length - 1]).toContain('알림 error 완결로 저장했습니다. 사진 1장은 올리지 못했습니다.');
  });
});
