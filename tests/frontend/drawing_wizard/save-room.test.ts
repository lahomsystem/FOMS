/** 도면방으로 보내는 일이 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import { cut, delayed, json, page as htmlPage, type Reply } from '../support/server';
import { done, look, sameSaving, settle, sheets, type SaveHands } from './save-kit';

const PREVIEW = 'GET /api/channel/push-preview';
const PUSH = 'POST /api/channel/push-manual';
const READY: Reply = () => json({ success: true, files_count: 3 });
const NO_ROOM: Reply = () => json({ success: false, error: 'manager_room_unresolved', message: '담당자 방을 찾지 못했습니다.' });
const NEEDS_NOTE: Reply = () => json({ success: false, message: '재전송 시 변경 내용을 적어 주세요.' }, 400);
const SENT: Reply = () => json({ success: true, files_count: 3, manager_room_sent: true });

const PREVIEWS: Reply[] = [
  READY, () => json({ success: true, files_count: 0 }), () => json({ success: true }), () => json({ success: false, files_count: 2, message: '볼 수 없습니다.' }), () => json({ success: 1, files_count: 2 }),
  () => json({ files_count: 1, success: true }, 500), () => htmlPage(500), () => json(null), () => cut,
];
const RESULTS: Reply[] = [
  SENT, () => json({ success: true, files_count: 2, message: '도면방에만 보냈습니다.' }), () => json({ success: true }), () => json({ success: true, files_count: 1, manager_room_sent: true, message: '글' }),
  () => json({ success: true, error: 'manager_room_unresolved' }), () => json({ success: 1, files_count: 2 }), () => json({ success: true, message: '재전송 시 변경 내용' }), () => json({ success: false, message: '막혔습니다.' }, 403), () => json({ error: 'manager_room_unresolved' }), () => json({ success: false }, 500), () => htmlPage(502), () => json(null), () => cut,
];

/** 부를 때마다 다음 답을 준다. 다 쓰면 마지막 답을 되풀이한다. */
function inTurn(...replies: Reply[]): Reply {
  let at = -1;
  return (sent) => { at = Math.min(at + 1, replies.length - 1); return replies[at]!(sent); };
}

test('미리 보기의 답과 고른 것에 따라 옛것과 같게 보낸다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    hands.on(PUSH, SENT);
    for (const preview of PREVIEWS) {
      for (const [opts, answer] of [[undefined, true], [undefined, false], [{ skipConfirm: true }, true], [{ skipConfirm: 1 }, false], [new MouseEvent('click'), false]] as const) {
        hands.on(PREVIEW, preview);
        hands.confirms.splice(0, 9, answer);
        looks.push(await done(hands, 'pushDrawingRoom', opts));
      }
    }
    return looks;
  });
});

test('보낸 결과를 옛것과 같게 알린다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    const looks = [];
    hands.on(PREVIEW, READY);
    for (const first of RESULTS) {
      hands.on(PUSH, first);
      looks.push(await done(hands, 'pushDrawingRoom', { skipConfirm: true }));
    }
    for (const second of RESULTS) {
      hands.on(PUSH, inTurn(NO_ROOM, second));
      for (const answer of [true, false]) {
        hands.confirms.splice(0, 9, answer);
        looks.push(await done(hands, 'pushDrawingRoom', { skipConfirm: true }));
      }
    }
    return looks;
  });
});

const area = (): HTMLTextAreaElement => document.getElementById('dws-note-input') as HTMLTextAreaElement;
const press = (id: string): void => { document.getElementById(id)!.click(); };

/** 바뀐 내용을 적는 창에서 한 가지를 하고 본다. */
async function step(hands: SaveHands, act: () => void): Promise<string> {
  act();
  await settle();
  return look(hands);
}

function write(value: string): void {
  area().value = value;
  area().dispatchEvent(new Event('input'));
}

test('다시 보낼 때 바뀐 내용을 적는 창이 옛것과 같다', async () => {
  const seen = await sameSaving(sheets({}), async (hands) => {
    hands.on(PREVIEW, READY);
    const looks: unknown[] = [];
    for (const first of [[NEEDS_NOTE], [NO_ROOM, NEEDS_NOTE]]) {
      for (const end of [(): void => { press('dws-note-cancel'); }, (): void => { document.getElementById('dws-note-dialog')!.dispatchEvent(new Event('cancel', { cancelable: true })); }, (): void => { press('dws-note-send'); }]) {
        hands.on(PUSH, inTurn(...first, SENT));
        looks.push(await done(hands, 'pushDrawingRoom'), document.activeElement?.id);
        looks.push(await done(hands, 'pushDrawingRoom'));   // 창이 떠 있는 동안에는 또 보내지 않는다
        looks.push(await step(hands, () => { press('dws-note-send'); }), document.activeElement?.id, await step(hands, () => { write('   '); }), await step(hands, () => { press('dws-note-send'); }));
        looks.push(await step(hands, () => { write(`  ${'가'.repeat(600)} `); }), await step(hands, end), await step(hands, () => { press('dws-note-send'); }));
      }
    }
    return looks;
  });
  const notes = seen.flatMap((one) => [...String(one).matchAll(/change_note[\\":]+(가+)/g)].map((found) => found[1]!.length));
  expect(notes).toEqual([500, 500]);
});

test('Esc 를 누르면 브라우저가 창을 닫기 전에 우리가 닫는다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    hands.on(PREVIEW, READY);
    hands.on(PUSH, NEEDS_NOTE);
    await done(hands, 'pushDrawingRoom');
    const escape = new Event('cancel', { cancelable: true });
    document.getElementById('dws-note-dialog')!.dispatchEvent(escape);
    await settle();
    return [escape.defaultPrevented, look(hands)];
  });
});

test('적는 창이 화면에 없으면 다시 보내지 않는다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    document.getElementById('dws-note-count')!.remove();
    hands.on(PREVIEW, READY);
    hands.on(PUSH, NEEDS_NOTE);
    return [await done(hands, 'pushDrawingRoom')];
  });
});

test('보내는 동안 단추가 꺼지고, 실패 알림의 [다시 시도]로 다시 보낸다', async () => {
  await sameSaving(sheets({}), async (hands) => {
    const slow = delayed();
    hands.on(PREVIEW, () => slow.reply);
    hands.on(PUSH, inTurn(() => json({ success: false, message: '잠시 뒤에' }, 503), () => cut, SENT));
    const looks: unknown[] = [await done(hands, 'pushDrawingRoom'), await done(hands, 'pushDrawingRoom')];
    slow.send(json({ success: true, files_count: 1 }));
    await settle();
    looks.push(look(hands));
    for (let turn = 0; turn < 2; turn += 1) looks.push(await step(hands, () => { document.querySelector<HTMLElement>('.dws-toast-retry')?.click(); }));
    return looks;
  });
});

test('볼 수만 있거나 단추가 없으면 옛것과 같다', async () => {
  const options = sheets({});
  options.loaded!.can_save = false;
  await sameSaving(options, async (hands) => {
    hands.on(PREVIEW, READY);
    hands.on(PUSH, SENT);
    const off = await done(hands, 'pushDrawingRoom');
    (document.getElementById('dws-btn-room-push') as HTMLButtonElement).disabled = false;
    const on = await done(hands, 'pushDrawingRoom');
    hands.get<{ roomPushBtn: unknown }>('els').roomPushBtn = null;
    return [off, on, await done(hands, 'pushDrawingRoom')];
  });
});
