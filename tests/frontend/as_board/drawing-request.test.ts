/** 'AS도면' 칸의 [도면팀 부탁] 창. */
import { describe, expect, it, vi } from 'vitest';

import { runOld, type Note } from './confirm-kit';
import { choose, fileDrag, paste, photoDrag } from './photo-events';
import { board, row, table } from './pieces';
import { cut, expectSame, json, page, type Options, type Stage } from './support';

const OLD = 'static/js/cs/as-dashboard-drawing-request.js';
const OLD_ORDER = 'static/js/cs/as-attachment-order.js';
const SEND = 'POST /api/orders/7/drawing/as/request';
const POP = '.erp-as-drawing-req-pop';
const MEMO = '#erp-as-drawing-req-memo';
const INPUT = `${POP} input[type="file"]`;
const ASK = '#as-row-7 [data-as-drawing-request]';
const OTHER = '#as-row-8 [data-as-drawing-request]';
const act = (name: string) => `${POP} [data-act="${name}"]`;

function asking(id: number, received = '2026-12-01'): string {
  const button = `<button type="button" class="erp-as-drawing-req-btn" data-as-drawing-request data-as-received="${received}"><span>도면팀</span> <span>부탁</span></button>`;
  return row({ id }).replace('</td><td class="erp-as-content-cell">', `${button}$&`);
}

const AS = board(table(asking(7), asking(8, '')) + '<p id="outside">바깥</p>');
const ELSEWHERE = '<main id="other"><p id="outside">다른 화면</p></main>';
const STATE = { title: '도면 "부탁" <함>', words: ['도면', '부탁함', ''] };
const done = (more: object = {}) => json({ success: true, data: { state: STATE, request_log_id: 55, ...more } });
const SHOT = new File(['1'], '가.png', { type: 'image/png' });
const MOVIE = new File(['2'], '나.mp4', { type: 'video/mp4' });
const PAPER = new File(['3'], '다.pdf', { type: 'application/pdf' });

let note: Note = () => undefined;

interface Upload {
  files: File[];
  onUploadProgress(info: { done: number; total: number }): void;
}

/** 올리는 함수 흉내. `ms` 뒤에 `ok` 개가 됐다고 답한다. */
const uploading = (ok: number, ms = 0) => async (request: Upload): Promise<object> => {
  note('올리기', { ...request, files: request.files.map((one) => one.name), onUploadProgress: undefined });
  request.onUploadProgress({ done: 0.6, total: request.files.length });
  if (ms) await new Promise((resolve) => { setTimeout(resolve, ms); });
  return { ok, total: request.files.length };
};

interface Setup {
  answers?: Options['answers'];
  upload?: ((request: Upload) => Promise<object>) | null;
  more?: Partial<Options>;
}

function setup({ answers = {}, upload = uploading(2), more = {} }: Setup = {}): Options {
  const { before, ...rest } = more;
  return {
    html: AS,
    answers: { [SEND]: done(), ...answers },
    scripts: [OLD_ORDER, OLD],
    tools: (given) => {
      note = given;
      return upload ? { fomsUploadOrderAttachmentsBatch: upload } : {};
    },
    before: () => {
      vi.spyOn(URL, 'createObjectURL').mockImplementation((one) => `blob:${encodeURIComponent((one as File).name)}`);
      vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
      before?.();
    },
    ...rest,
  };
}

/** 창이 남은 채로 끝나지 않게 닫는다. 닫기 전 화면을 적어 둔다. */
async function shut({ keep, key }: Stage): Promise<void> {
  keep();
  await key('body', 'Escape');
}

async function attach({ send }: Stage, ...files: File[]): Promise<void> {
  await send(INPUT, choose(INPUT, ...files));
}

async function fill(stage: Stage, ...files: File[]): Promise<void> {
  await stage.press(ASK);
  await stage.put(MEMO, ' 오른쪽 문짝\n원래 크기 ', 'input');
  if (files.length) await attach(stage, ...files);
}

const sends = (log: unknown[]) => log.filter((one) => (one as unknown[])[0] === SEND);
const text = (log: unknown[]) => JSON.stringify(log);
const windows = (screen: string | undefined) => (screen ?? '').split('role="dialog"').length - 1;

describe('부탁 창 열고 닫기', () => {
  it('단추로 열고 같은 단추로 닫으며, 다른 줄의 단추를 누르면 그 줄의 창으로 바뀐다', async () => {
    const { screens } = await expectSame(setup(), async (stage) => {
      await fill(stage, SHOT);
      stage.keep();
      await stage.press(OTHER);
      stage.keep();
      await stage.press(`${OTHER} span`);
      stage.keep();
      await stage.press(ASK);
      await shut(stage);
    });
    expect(screens[2]).not.toContain('role="dialog"');
    expect(windows(screens[3])).toBe(1);
    expect(screens[3]).toContain('가.png');
  });

  it('Esc · 바깥 누르기 · 닫기 단추로 닫고, 닫기 단추는 부탁 단추에 초점을 돌려준다', async () => {
    await expectSame(setup(), async (stage) => {
      const { press, keep, key } = stage;
      await fill(stage);
      await key(MEMO, 'a');
      await press(`${POP} .erp-as-drawing-req-pop__title`);
      keep();
      await key('body', 'Escape');
      keep();
      await press(ASK);
      await press('#outside');
      keep();
      await press(ASK);
      await press(act('close'));
    });
  });

  it('담는 도구가 없으면 파일 줄을 감추고 글만 보낸다', async () => {
    const { log, screens } = await expectSame(setup(), async (stage) => {
      // 새 화면은 도구를 스스로 내놓으므로, 켠 뒤에 걷는다.
      Reflect.deleteProperty(window, 'fomsAsAttachmentOrder');
      (Reflect.get(window, 'fomsHub') as { offered: Map<string, unknown> } | undefined)?.offered.delete('fomsAsAttachmentOrder');
      await fill(stage);
      stage.keep();
      await stage.press(act('send'));
    });
    expect(screens[0]).toContain('erp-as-drawing-req-pop__bar" hidden');
    expect(sends(log)).toHaveLength(1);
  });

  it.each([['아래', { top: 100, bottom: 120, right: 900 }], ['위', { top: 700, bottom: 720, right: 1500 }], ['왼쪽 끝', { top: 10, bottom: 30, right: 20 }]])(
    '단추 %s 자리에 놓는다', async (_name, rect) => {
      await expectSame(setup({ more: { before: () => { vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue(rect as DOMRect); } } }), async (stage) => {
        await stage.press(ASK);
        await shut(stage);
      });
    });

  it('화면 크기를 키운 화면에서는 배율로 나눈다', async () => {
    const zoom = (): void => {
      document.documentElement.setAttribute('data-foms-ui-zoom', '1.25');
      vi.stubGlobal('fomsUiZoom', () => 1.25);
      vi.spyOn(Element.prototype, 'getBoundingClientRect').mockReturnValue({ top: 100, bottom: 120, right: 900 } as DOMRect);
    };
    await expectSame(setup({ more: { before: zoom } }), async (stage) => {
      await stage.press(ASK);
      await shut(stage);
    });
    document.documentElement.removeAttribute('data-foms-ui-zoom');
  });

  it('가능시간 창과는 서로 건드리지 않고 바깥 누르기로만 닫는다', async () => {
    const { screens } = await expectSame(setup(), async (stage) => {
      const { press, keep } = stage;
      await fill(stage);
      await press('#as-row-7 .erp-as-avail-chip');
      keep();
      await press(ASK);
      keep();
      await shut(stage);
    });
    expect(screens[0]).not.toContain('erp-as-drawing-req-pop');
    expect(screens[1]).toContain('원래 크기');
  });
});

describe('사진과 동영상 담기', () => {
  it('고르기 · 붙여 넣기 · 끌어다 놓기로 담고, 다른 파일은 받지 않는다', async () => {
    const { log } = await expectSame(setup(), async (stage) => {
      const { press, send, keep } = stage;
      await press(ASK);
      await press(act('pick'));
      await attach(stage, SHOT, PAPER);
      keep();
      await send(MEMO, paste(new File(['4'], 'image.png', { type: 'image/jpeg' }), new File(['5'], 'b.webp', { type: 'image/webp' }), new File(['6'], 'c.gif', { type: 'image/gif' }), '글'));
      keep();
      await send(MEMO, paste('글만'));
      await send(POP, fileDrag('dragover', MOVIE));
      keep();
      await send(POP, fileDrag('dragleave', MOVIE));
      await send(POP, fileDrag('dragover', MOVIE));
      await send(POP, fileDrag('drop', MOVIE));
      keep();
      await send(POP, photoDrag('dragover'));
      await send(POP, photoDrag('drop'));
      await send(POP, fileDrag('drop', PAPER));
      await shut(stage);
    });
    expect(text(log)).toContain('사진과 동영상만 담을 수 있어요.');
  });

  it('붙여 넣기와 끌어다 놓기는 브라우저가 따로 처리하지 않게 막는다', async () => {
    await expectSame(setup(), async (stage) => {
      await stage.press(ASK);
      const passed = [
        await stage.send(MEMO, paste(SHOT)), await stage.send(MEMO, paste('글')),
        await stage.send(POP, fileDrag('dragover')), await stage.send(POP, fileDrag('drop')),
        await stage.send(POP, photoDrag('dragover')), await stage.send(POP, photoDrag('drop')),
      ];
      expect(passed).toEqual([false, true, false, false, true, true]);
      await shut(stage);
    });
  });
});

describe('부탁 보내기', () => {
  it('글만 보내면 칸에 지금 상태를 적는다', async () => {
    const { log, screens } = await expectSame(setup(), async (stage) => {
      await fill(stage);
      await stage.press(act('send'));
    });
    expect(text(log)).toContain('도면 담당 폰에 알림이 가요.');
    expect(screens[0]).toContain('href="/edit/7"');
  });

  it('보냈다는 알림은 2초 뒤에 닫힌다', async () => {
    const { log } = await expectSame(setup(), async (stage) => {
      await fill(stage);
      await stage.press(act('send'));
      await stage.pass(1999);
      expect(text(stage.log())).not.toContain('알림 닫기');
      await stage.pass(1);
    });
    expect(text(log)).toContain('알림 닫기');
  });

  it.each([['모두 올림', uploading(2)], ['하나 실패', uploading(1)], ['던짐', async () => { throw new Error('실패'); }], ['개수 없는 답', async () => ({})], ['도구 없음', null]])(
    '파일을 올리는 일이 %s', async (_name, upload) => {
      await expectSame(setup({ upload }), async (stage) => {
        await fill(stage, SHOT, MOVIE);
        await stage.press(act('send'));
      });
    });

  it('기록 번호가 없으면 파일은 못 올린 것으로 알린다', async () => {
    const { log } = await expectSame(setup({ answers: { [SEND]: done({ request_log_id: null, state: null }) } }), async (stage) => {
      await fill(stage, SHOT);
      await stage.press(act('send'));
    });
    expect(text(log)).toContain('1개를 못 올렸어요');
  });

  it.each([
    ['거절', json({ success: false, error: '권한이 없습니다.' }, 403)],
    ['까닭 없는 거절', json({ success: false })],
    ['빈 답', json(null)],
    ['로그인 화면', page(200)],
    ['끊김', cut],
  ])('저장 답이 %s이면 창이 남아 다시 보낼 수 있다', async (_name, answer) => {
    const { log } = await expectSame(setup({ answers: { [SEND]: [answer, done()] } }), async (stage) => {
      await fill(stage);
      await stage.press(act('send'));
      stage.keep();
      await stage.press(act('send'));
    });
    expect(sends(log)).toHaveLength(2);
  });

  it.each([['상태 있음', { state: STATE }], ['상태 없음', { state: { words: [] } }], ['값 없음', undefined]])(
    '이미 부탁한 건이면(%s) 창을 닫고 칸을 맞춘다', async (_name, data) => {
      const answer = json({ success: false, code: 'AS_DRAWING_OPEN', error: '이미 부탁했습니다.', data }, 409);
      const { screens } = await expectSame(setup({ answers: { [SEND]: answer } }), async (stage) => {
        await fill(stage);
        await stage.press(act('send'));
      });
      expect(screens[0]).not.toContain('role="dialog"');
    });

  it.each([['Ctrl', { ctrlKey: true }, 1], ['Command', { metaKey: true }, 1], ['아무것도 안', {}, 0], ['한글을 짓는 중에 Ctrl', { ctrlKey: true, isComposing: true }, 0]])(
    '%s 누르고 Enter', async (_name, keys, count) => {
      const { log } = await expectSame(setup(), async (stage) => {
        await fill(stage);
        await stage.key(MEMO, 'Enter', keys);
        await shut(stage);
      });
      expect(sends(log)).toHaveLength(count);
    });

  it('알림 띠가 없으면 경고 창으로 알린다', async () => {
    const { log } = await expectSame(setup({ more: { html: AS.replace('id="saveToast"', 'id="noToast"') } }), async (stage) => {
      await fill(stage);
      await stage.press(act('send'));
    });
    expect(text(log)).toContain('경고');
  });

  it('올리는 동안에는 닫히지 않고, 다른 단추를 눌러도 그대로이며, 한 번만 보낸다', async () => {
    const { log } = await expectSame(setup({ upload: uploading(1, 500) }), async (stage) => {
      const { press, key, keep, pass } = stage;
      await fill(stage, SHOT);
      await press(act('send'));
      keep();
      await press(act('close'));
      await press(OTHER);
      await press(ASK);
      await press('#outside');
      await key('body', 'Escape');
      await key(MEMO, 'Enter', { ctrlKey: true });
      keep();
      await pass(500);
    });
    expect(sends(log)).toHaveLength(1);
  });
});

describe('창을 열어 둔 채 화면을 옮기면', () => {
  it('창과 적던 것이 남고, 붙여 넣기 · 끌어다 놓기 · Esc 가 그대로 된다', async () => {
    const { screens } = await expectSame(setup(), async (stage) => {
      const { send, swap, keep, key, press } = stage;
      await fill(stage, SHOT);
      await swap(ELSEWHERE);
      keep();
      await send(MEMO, paste(SHOT));
      await send(POP, fileDrag('drop', MOVIE));
      keep();
      await key('body', 'Escape');
      keep();
      await swap(AS);
      await press(ASK);
      await shut(stage);
    });
    expect(windows(screens[0])).toBe(1);
    expect(windows(screens[1])).toBe(1);
    expect(screens[2]).not.toContain('role="dialog"');
    expect(screens[3]).toContain('나.mp4');
  });

  it('다른 화면에서 바깥을 누르면 닫힌다', async () => {
    const { screens } = await expectSame(setup(), async (stage) => {
      await fill(stage);
      await stage.swap(ELSEWHERE);
      await stage.press('#outside');
    });
    expect(screens[0]).not.toContain('role="dialog"');
  });

  it('돌아와 다른 줄의 단추를 누르면 창은 하나다', async () => {
    const { screens } = await expectSame(setup(), async (stage) => {
      await fill(stage);
      await stage.swap(AS);
      await stage.press(OTHER);
      stage.keep();
      await stage.press(ASK);
      await shut(stage);
    });
    expect(windows(screens[0])).toBe(1);
    expect(screens[1]).toContain('원래 크기');
  });

  it('남은 창에서 보내면 한 번만 나가고 알린다', async () => {
    const { log } = await expectSame(setup(), async (stage) => {
      await fill(stage, SHOT);
      await stage.swap(ELSEWHERE);
      await stage.press(act('send'));
    });
    expect(sends(log)).toHaveLength(1);
  });

  it('올리는 중에 옮겼다 돌아와도 창이 닫히지 않고, 끝나면 닫힌다', async () => {
    const { screens } = await expectSame(setup({ upload: uploading(1, 500) }), async (stage) => {
      await fill(stage, SHOT);
      await stage.press(act('send'));
      await stage.swap(ELSEWHERE);
      await stage.swap(AS);
      await stage.press(OTHER);
      await stage.press(act('close'));
      stage.keep();
      await stage.pass(500);
    });
    expect(windows(screens[0])).toBe(1);
    expect(windows(screens[1])).toBe(0);
  });

  it('닫아 둔 글은 화면을 옮겼다 돌아와도 남는다', async () => {
    const { screens } = await expectSame(setup(), async (stage) => {
      await fill(stage, SHOT);
      await stage.key('body', 'Escape');
      await stage.swap(ELSEWHERE);
      await stage.swap(AS);
      await stage.press(ASK);
      await shut(stage);
    });
    expect(screens[0]).toContain('원래 크기');
    expect(screens[0]).toContain('가.png');
  });

  it('보낸 주문의 적던 것은 다시 열어도 남지 않는다', async () => {
    const { log, screens } = await expectSame(setup(), async (stage) => {
      await stage.press(ASK);
      await stage.put(MEMO, '손잡이 방향 바꿈', 'input');
      await stage.key('body', 'Escape');
      await stage.press(ASK);
      await stage.press(act('send'));
      await stage.settle();
      await stage.swap(AS);
      await stage.press(ASK);
      stage.keep();
      await shut(stage);
    });
    expect(sends(log)).toHaveLength(1);
    expect(screens[0]).toContain('role="dialog"');
    expect(screens[0]).not.toContain('손잡이 방향');
  });
});

describe('옛 부탁 스크립트가 함께 있으면', () => {
  it.each([['먼저 켜졌으면', true], ['나중에 켜지면', false]])('%s 창은 하나만 열리고 한 번만 보낸다', async (_name, first) => {
    let drop = (): void => undefined;
    const before = (): void => { if (first) drop = runOld(OLD); };
    const { log, screens } = await expectSame(setup({ more: { scripts: [OLD_ORDER], before } }), async (stage) => {
      if (!first) drop = runOld(OLD);
      await fill(stage);
      stage.keep();
      await stage.press(act('send'));
      drop();
    });
    expect(windows(screens[0])).toBe(1);
    expect(sends(log)).toHaveLength(1);
  });

  it('새 창을 열어 둔 뒤 옛 스크립트가 켜지면 새 창은 닫히고 옛 창만 열린다', async () => {
    let drop = (): void => undefined;
    const { screens } = await expectSame(setup({ more: { scripts: [OLD_ORDER] } }), async (stage) => {
      drop = runOld(OLD);
      await stage.press(ASK);
      await shut(stage);
      drop();
    });
    expect(windows(screens[0])).toBe(1);
  });
});
