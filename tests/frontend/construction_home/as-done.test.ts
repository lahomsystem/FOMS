import { describe, expect, it, vi } from 'vitest';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { CANCEL, DONE, EDIT, FORM_EDIT, NEW, PHOTO, broken, doneVisit, film, messages, noteMessage, openVisit, photo, uploaded, uploads } from './as-visit-screen';
import { NOW, bodies, only, same } from './phone-screen';
import type { Screen } from './phone-screen';

const SUBMIT = '[data-asdone-act="submit"]';
const SAVE = '[data-asdone-act="save"]';
const TEXT = `${NEW} [data-asdone-text]`;
const FILES = `${NEW} [data-asdone-file]`;
const SAVED: Reply = () => json({ success: true, data: { log_id: 30 } });
const UNKNOWN = '저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

const REFUSALS: [string, Reply, string][] = [
  ['거절(409)', () => json({ success: false, error: '이미 완료한 AS입니다.', message: '다른 글' }, 409), '이미 완료한 AS입니다.'],
  ['권한 없음(403)', () => json({ success: false, message: '담당한 현장이 아닙니다.' }, 403), '담당한 현장이 아닙니다.'],
  ['까닭 없는 거절(400)', () => json({ success: false }, 400), UNKNOWN],
  ['서버 오류 화면', () => page(500), UNKNOWN],
  ['끊김', () => cut, '인터넷 연결을 확인해 주세요.'],
];

const key = (target: EventTarget, name: string, shiftKey = false): boolean => target.dispatchEvent(new KeyboardEvent('keydown', { key: name, shiftKey, bubbles: true, cancelable: true }));

describe('처리 내용과 사진 칸', () => {
  it('글을 적어야 완료 단추가 켜지고, 빈칸만 적으면 꺼진다', async () => {
    const did = await same({ html: openVisit }, ({ write, look, find, did: log }) => {
      for (const text of ['  ', '경첩 교체', '']) {
        write(TEXT, text);
        log.push(['꺼짐', find<HTMLButtonElement>(SUBMIT).disabled]);
        look(text);
      }
    });
    expect(only(did, '꺼짐')).toEqual([[true], [false], [true]]);
  });

  it('고른 사진과 영상을 차례로 보이고, 지우면 임시 주소도 놓아준다', async () => {
    const did = await same({ html: openVisit }, async ({ choose, press, look, find, did: log }) => {
      choose(FILES, [photo('하나'), film('둘')]);
      choose(FILES, [photo('셋')]);
      look('고른 뒤');
      await press('[data-asdone-new="1"] .fld-asdone__x');
      await press('[data-asdone-new="2"] .fld-asdone__x');
      log.push(['장수', find('[data-asdone-count]').textContent]);
    });
    expect(only(did, 'revoke')).toEqual([['blob:1']]);
    expect(only(did, '장수')).toEqual([['1장']]);
  });

  it('안내 글과 앞 화면이 남긴 말은 문서를 새로 열었을 때만 맞추고, 셸이 화면을 갈아 끼우면 그대로 둔다', async () => {
    const did = await same({ html: doneVisit }, async (screen) => {
      const hint = (): void => { screen.did.push(['안내', screen.find(`${FORM_EDIT} [data-asdone-hint]`).textContent]); };
      hint();
      window.sessionStorage.setItem('foms-asdone-msg', '남은 말');
      await screen.comeBack();
      hint();
      screen.look('돌아온 뒤');
      screen.did.push(['남긴 글', window.sessionStorage.getItem('foms-asdone-msg')]);
      window.sessionStorage.removeItem('foms-asdone-msg');
    });
    expect(only(did, '남긴 글')).toEqual([['남은 말']]);
    expect(new Set(only(did, '안내').map(String)).size).toBe(2);
  });

  it('사진 칸을 누르면 갤러리도 고를 수 있게 준비한다', async () => {
    const did = await same({ html: openVisit }, async ({ find, press, did: log }) => {
      await press(FILES);
      log.push(['카메라만', find(FILES).hasAttribute('capture')]);
      vi.stubGlobal('fomsPrepAsPhotoInput', (input: HTMLElement) => { log.push(['준비', input.hasAttribute('capture')]); });
      await press('[data-asdone-form="left"] [data-asdone-file]');
    });
    expect(only(did, '카메라만')).toEqual([[false]]);
    expect(only(did, '준비')).toEqual([[true]]);
  });

  it('아래 막대의 완료를 누르면 완료 탭을 열고 글 칸에 초점을 둔다', async () => {
    await same({ html: openVisit }, async ({ press, find, did }) => {
      await press('[data-asdone-act="go"]');
      did.push(['초점', document.activeElement === find(TEXT)]);
      find('[data-fld-tab-key="done"]').remove();
      await press('[data-asdone-act="go"]');
    }).then((did) => {
      expect(only(did, '초점')).toEqual([[true]]);
      expect(only(did, 'assign')).toEqual([['/erp/construction/dashboard?focus_order=7&tab=done']]);
    });
  });
});

describe('AS 처리 완료', () => {
  const send = async ({ write, press }: Screen, text = ' 경첩 교체 '): Promise<void> => {
    write(TEXT, text);
    await press(SUBMIT);
  };

  it('완료한 뒤 받은 기록에 사진을 묶고 완료 탭으로 다시 연다', async () => {
    const did = await same({ html: openVisit, replies: { [DONE]: SAVED } }, async (screen) => {
      uploads(screen, uploaded(60));
      screen.choose(FILES, [photo('하나'), film('둘')]);
      await send(screen);
    });
    expect(bodies(did)).toEqual([{ note: '경첩 교체', idempotency_key: `asdone-7-${NOW}-3` }]);
    expect(only(did, 'upload')).toEqual([[{ orderId: '7', files: ['하나.jpg', '둘.mp4'], folder: 'orders/7/attachments', category: 'as', asLogId: 30, sortOrders: [0, 1], useDirectUpload: true }]]);
    expect(only(did, 'replace')).toEqual([['http://localhost:3000/erp/construction/dashboard?focus_order=7&tab=done']]);
  });

  it.each(REFUSALS)('%s 이면 까닭을 보이고, 같은 글로 다시 누르면 같은 열쇠를 보낸다', async (_name, reply, text) => {
    const did = await same({ html: openVisit, replies: { [DONE]: reply } }, async (screen) => {
      await send(screen);
      noteMessage(screen);
      await screen.press(SUBMIT);
      await send(screen, '문짝 교체');
    });
    const keys = bodies(did).map((body) => (body as { idempotency_key: string }).idempotency_key);
    expect(messages(did)).toEqual([text]);
    expect(keys).toEqual([`asdone-7-${NOW}-1`, `asdone-7-${NOW}-1`, `asdone-7-${NOW}-2`]);
    expect(only(did, 'replace')).toHaveLength(0);
  });

  it('보내는 중에는 글을 고쳐도 단추가 꺼져 있고 두 번 보내지 않는다', async () => {
    let wait = delayed();
    const did = await same({ html: openVisit, replies: { [DONE]: () => wait.reply } }, async (screen) => {
      wait = delayed();
      await send(screen);
      screen.look('보내는 중');
      screen.write(TEXT, '더 적음');
      screen.find<HTMLButtonElement>(SUBMIT).disabled = false;
      await screen.press(SUBMIT);
      wait.send(json({ success: true, data: { log_id: 30 } }));
    });
    expect(only(did, 'fetch')).toHaveLength(1);
    expect(only(did, 'replace')).toHaveLength(1);
  });

  it('보내는 중에 화면을 떠나도 답을 받으면 완료 탭으로 다시 연다', async () => {
    let wait = delayed();
    const did = await same({ html: openVisit, replies: { [DONE]: () => wait.reply } }, async (screen) => {
      wait = delayed();
      await send(screen);
      await screen.comeBack();
      wait.send(json({ success: true, data: { log_id: 30 } }));
    });
    expect(only(did, 'replace')).toHaveLength(1);
  });

  it.each([
    ['일부만 올라감', uploaded(60, 1), 1],
    ['도중에 멈춤', broken, 2],
    ['알 수 없는 답', () => ({}), 2],
  ])('사진이 %s 이면 다시 연 화면에 못 올린 장수를 한 번만 알린다', async (_name, answer, failed) => {
    const did = await same({ html: openVisit, replies: { [DONE]: SAVED } }, async (screen) => {
      uploads(screen, answer);
      screen.choose(FILES, [photo('하나'), photo('둘')]);
      await send(screen);
      await screen.openAgain();
      noteMessage(screen);
      screen.did.push(['남은 글', window.sessionStorage.length]);
    });
    expect(messages(did)).toEqual([`사진 ${failed}장을 올리지 못했습니다. [고치기]에서 다시 올려 주세요.`]);
    expect(only(did, '남은 글')).toEqual([[0]]);
  });

  it('올리는 스크립트가 없거나 기록 번호를 못 받으면 모두 못 올린 것으로 센다', async () => {
    let answer: Reply = SAVED;
    for (const [reply, ready] of [[SAVED, false], [() => json({ success: true }), true]] as [Reply, boolean][]) {
      answer = reply;
      const did = await same({ html: openVisit, replies: { [DONE]: (sent) => answer(sent) } }, async (screen) => {
        if (ready) uploads(screen);
        screen.choose(FILES, [photo('하나')]);
        await send(screen);
        await screen.openAgain();
        noteMessage(screen);
      });
      expect(only(did, 'upload')).toHaveLength(0);
      expect(messages(did)).toEqual(['사진 1장을 올리지 못했습니다. [고치기]에서 다시 올려 주세요.']);
    }
  });
});

describe('완료한 내용 고치기', () => {
  it('고치기를 누르면 칸을 펼치고 글 칸에 초점을 둔다', async () => {
    const did = await same({ html: doneVisit }, async ({ press, find, did: log }) => {
      await press('[data-asdone-act="edit"]');
      log.push(['초점', document.activeElement === find(`${FORM_EDIT} textarea`), find<HTMLButtonElement>(SAVE).disabled, find(SAVE).hidden]);
    });
    expect(only(did, '초점')).toEqual([[true, false, false]]);
  });

  it.each<[string, Reply, number]>([['지워짐', () => json({ success: true }), 0], ['못 지움', () => json({ success: false }, 409), 1], ['끊김', () => cut, 1]])('글을 저장한 뒤 지운 사진을 지우고 새 사진을 뒤에 붙인다: %s', async (_name, reply, failed) => {
    const did = await same({ html: doneVisit, replies: { [EDIT]: () => json({ success: true }), [PHOTO]: reply } }, async (screen) => {
      uploads(screen, uploaded(60));
      await screen.press('[data-asdone-act="edit"]');
      await screen.press('[data-asdone-existing="51"] .fld-asdone__x');
      screen.choose(`${FORM_EDIT} [data-asdone-file]`, [photo('새것')]);
      await screen.press(SAVE);
      screen.did.push(['남긴 글', window.sessionStorage.getItem('foms-asdone-msg')]);
    });
    expect(bodies(did)).toEqual([{ note: '경첩을 갈았습니다.' }, null]);
    expect(only(did, 'upload')).toMatchObject([[{ asLogId: '30', sortOrders: [1] }]]);
    expect(only(did, '남긴 글')).toEqual([[failed ? '사진 1장을 올리지 못했습니다. [고치기]에서 다시 올려 주세요.' : null]]);
  });

  it.each(REFUSALS)('%s 이면 사진은 건드리지 않고 까닭을 보인다', async (_name, reply, text) => {
    const did = await same({ html: doneVisit, replies: { [EDIT]: reply } }, async (screen) => {
      await screen.press('[data-asdone-act="edit"]');
      await screen.press('[data-asdone-existing="51"] .fld-asdone__x');
      await screen.press(SAVE);
      noteMessage(screen);
    });
    expect(only(did, 'fetch')).toHaveLength(1);
    expect(messages(did)).toEqual([text]);
  });
});

describe('완료 취소 창', () => {
  it('열면 그대로 두기에 초점을 두고, 닫으면 연 단추로 돌려준다', async () => {
    const did = await same({ html: doneVisit }, async (screen) => {
      const { press, find, did: log } = screen;
      const closes: (() => unknown)[] = [() => press('[data-asdone-act="keep"]'), () => press('[data-asdone-dialog]'), () => key(document.body, 'Escape')];
      for (const close of closes) {
        await press('#ask');
        await press('#card');
        log.push(['연 뒤', find('[data-asdone-dialog]').hidden, document.activeElement?.getAttribute('data-asdone-act')]);
        await close();
        log.push(['닫은 뒤', find('[data-asdone-dialog]').hidden, document.activeElement?.id]);
      }
    });
    expect(only(did, '연 뒤')).toEqual(Array.from({ length: 3 }, () => [false, 'keep']));
    expect(only(did, '닫은 뒤')).toEqual(Array.from({ length: 3 }, () => [true, 'ask']));
  });

  it('창이 열려 있으면 Tab 이 창 밖으로 나가지 않는다', async () => {
    const did = await same({ html: doneVisit }, async ({ press, find, did: log }) => {
      const tab = (shift = false): void => { log.push(['탭 키', key(document.body, 'Tab', shift), document.activeElement?.getAttribute('data-asdone-act')]); };
      tab();
      await press('#ask');
      tab(true);
      tab(true);
      tab();
      tab();
      find('#ask').focus();
      tab();
      find<HTMLButtonElement>('[data-asdone-act="cancel-do"]').disabled = true;
      tab();
      log.push(['다른 키', key(document.body, 'a')]);
    });
    expect(only(did, '탭 키')).toEqual([[true, null], [false, 'cancel-do'], [true, 'cancel-do'], [false, 'keep'], [true, 'keep'], [false, 'keep'], [false, 'keep']]);
  });

  it('취소되면 완료 탭으로 다시 연다. 두 번 눌러도 한 번만 보낸다', async () => {
    const did = await same({ html: doneVisit, replies: { [CANCEL]: () => json({ success: true }) } }, async ({ press, find }) => {
      await press('#ask');
      const button = find('[data-asdone-act="cancel-do"]');
      button.click();
      button.click();
    });
    expect(bodies(did)).toEqual([{}]);
    expect(only(did, 'replace')).toHaveLength(1);
  });

  it.each(REFUSALS)('%s 이면 창을 닫고 까닭을 보이며 다시 누를 수 있다', async (_name, reply, text) => {
    const did = await same({ html: doneVisit, replies: { [CANCEL]: reply } }, async (screen) => {
      await screen.press('#ask');
      await screen.press('[data-asdone-act="cancel-do"]');
      noteMessage(screen);
      await screen.press('#ask');
      await screen.press('[data-asdone-act="cancel-do"]');
    });
    expect(messages(did)).toEqual([text]);
    expect(only(did, 'fetch')).toHaveLength(2);
  });
});
