import { describe, expect, it, vi } from 'vitest';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { DONE, LEFT, NEW, REGISTER, broken, messages, noteMessage, openVisit, photo, uploaded, uploads } from './as-visit-screen';
import { NOW, bodies, only, same } from './phone-screen';
import type { Screen } from './phone-screen';

const AGAIN = '[data-asleft-submit]';
const SAVED: Reply = () => json({ success: true, data: { log_id: 30 } });
const REGISTERED: Reply = () => json({ success: true });
const BACK = '/erp/construction/dashboard?date=2026-05-06';

function choice({ find }: Screen, value: 'done' | 'left'): void {
  const radio = find<HTMLInputElement>(`[data-asleft-pick][value="${value}"]`);
  radio.checked = true;
  radio.dispatchEvent(new Event('change', { bubbles: true }));
}

/** '추가AS 필요'를 고르고 두 칸을 채운다. */
function fill(screen: Screen, made: string[] = [], left: string[] = []): void {
  choice(screen, 'left');
  screen.write(`${NEW} textarea`, ' 경첩 교체 ');
  screen.write(`${LEFT} textarea`, ' 문짝 흠집 ');
  if (made.length) screen.choose(`${NEW} [data-asdone-file]`, made.map(photo));
  if (left.length) screen.choose(`${LEFT} [data-asdone-file]`, left.map(photo));
}

const keysOf = (did: Parameters<typeof bodies>[0]): string[] => bodies(did).map((body) => (body as { idempotency_key: string }).idempotency_key);

describe('추가AS 필요 고르기', () => {
  it('고르면 남은 AS 칸과 단추가 나오고, 되돌리면 처음 글로 돌아온다', async () => {
    const did = await same({ html: openVisit }, (screen) => {
      const { find, did: log } = screen;
      for (const value of ['left', 'done', 'left'] as const) {
        choice(screen, value);
        log.push(['고름', find(LEFT).hidden, find(AGAIN).hidden, find('[data-asdone-act="submit"]').hidden, find('[data-asdone-phototitle]').textContent]);
        screen.look(value);
      }
    });
    expect(only(did, '고름')).toEqual([[false, false, true, '조치 뒤 사진'], [true, true, false, '완결 사진'], [false, false, true, '조치 뒤 사진']]);
  });

  it('두 칸을 다 적어야 단추가 켜진다', async () => {
    const did = await same({ html: openVisit }, (screen) => {
      const { find, write, did: log } = screen;
      choice(screen, 'left');
      for (const [form, text] of [[NEW, '경첩 교체'], [LEFT, '문짝 흠집'], [NEW, ' ']] as const) {
        write(`${form} textarea`, text);
        log.push(['꺼짐', find<HTMLButtonElement>(AGAIN).disabled]);
        screen.look(text);
      }
    });
    expect(only(did, '꺼짐')).toEqual([[true], [false], [true]]);
  });

  it('다 적지 않았으면 눌러도 보내지 않는다', async () => {
    const did = await same({ html: openVisit }, async (screen) => {
      choice(screen, 'left');
      screen.write(`${NEW} textarea`, '경첩 교체');
      screen.find<HTMLButtonElement>(AGAIN).disabled = false;
      await screen.press(AGAIN);
    });
    expect(only(did, 'fetch')).toHaveLength(0);
  });
});

describe('올리고 다시 접수하기', () => {
  it('완료 · 처리한 사진 · 남은 곳 사진 · 접수 차례로 하고 목록으로 돌아간다', async () => {
    const did = await same({ html: openVisit, replies: { [DONE]: SAVED, [REGISTER]: REGISTERED } }, async (screen) => {
      vi.stubGlobal('fomsFlashToast', (text: string) => { screen.did.push(['토스트', text]); });
      uploads(screen, uploaded(60), uploaded(70));
      fill(screen, ['하나', '둘'], ['셋']);
      await screen.press(AGAIN);
    });
    expect(did.map(([what]) => what).filter((what) => what === 'fetch' || what === 'upload')).toEqual(['fetch', 'upload', 'upload', 'fetch']);
    expect(bodies(did)).toEqual([
      { note: '경첩 교체', idempotency_key: `asleft-done-7-${NOW}` },
      { as_content: '문짝 흠집', source_screen: 'erp_construction_dashboard', idempotency_key: `asleft-reg-7-${NOW}`, reception_attachment_ids: [70] },
    ]);
    expect(only(did, 'upload')).toMatchObject([[{ asLogId: 30, sortOrders: [0, 1] }], [{ asLogId: null, sortOrders: null }]]);
    expect(only(did, '토스트')).toEqual([['처리한 내용을 올리고 다시 AS 접수했습니다.']]);
    expect(only(did, 'assign')).toEqual([[BACK]]);
  });

  it.each([[{ sent: false, message: '알림을 보내지 못했습니다.' }, 1], [{ sent: true, message: '보냈습니다.' }, 0]])('접수 알림 결과가 %j 이면 못 보낸 것만 알린다', async (push, times) => {
    const did = await same({ html: openVisit, replies: { [DONE]: SAVED, [REGISTER]: () => json({ success: true, channel_push: push }) } }, async (screen) => {
      fill(screen);
      await screen.press(AGAIN);
    });
    expect(only(did, 'alert')).toHaveLength(times);
    expect(only(did, 'assign')).toEqual([[BACK]]);
  });

  it.each<[string, Reply, string]>([
    ['거절(409)', () => json({ success: false, error: '이미 완료한 AS입니다.' }, 409), '이미 완료한 AS입니다.'],
    ['권한 없음(403)', () => json({ success: false, message: '담당한 현장이 아닙니다.' }, 403), '담당한 현장이 아닙니다.'],
    ['서버 오류 화면', () => page(500), '저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
    ['끊김', () => cut, '인터넷 연결을 확인해 주세요.'],
  ])('완료가 %s 이면 까닭을 보이고 모두 다시 고칠 수 있다', async (_name, reply, text) => {
    const did = await same({ html: openVisit, replies: { [DONE]: reply } }, async (screen) => {
      fill(screen, ['하나']);
      await screen.press(AGAIN);
      noteMessage(screen);
      screen.look('멈춤');
      vi.spyOn(Date, 'now').mockReturnValue(NOW + 1);
      await screen.press(AGAIN);
      screen.write(`${NEW} textarea`, '손잡이 교체');
      await screen.press(AGAIN);
    });
    expect(messages(did)).toEqual([text]);
    expect(keysOf(did)).toEqual([`asleft-done-7-${NOW}`, `asleft-done-7-${NOW}`, `asleft-done-7-${NOW + 1}`]);
  });

  it('사진을 다 못 올리면 접수를 미루고, 다시 누르면 못 올린 사진만 올린다', async () => {
    const did = await same({ html: openVisit, replies: { [DONE]: SAVED, [REGISTER]: REGISTERED } }, async (screen) => {
      uploads(screen, uploaded(60, 0), broken, uploaded(80), uploaded(90));
      fill(screen, ['하나', '둘'], ['셋']);
      await screen.press(AGAIN);
      noteMessage(screen);
      screen.look('멈춤');
      await screen.press(AGAIN);
    });
    expect(messages(did)).toEqual(['처리한 내용은 저장했습니다. 사진 2장을 올리지 못해 다시 접수는 아직입니다. 아래 단추를 한 번 더 눌러 주세요.']);
    expect(only(did, 'upload').map(([sent]) => (sent as { files: string[] }).files)).toEqual([['하나.jpg', '둘.jpg'], ['셋.jpg'], ['하나.jpg'], ['셋.jpg']]);
    expect(only(did, 'fetch').map(([, url]) => url)).toEqual(['/api/orders/7/as/installer-done', '/api/orders/7/as/register']);
    expect(bodies(did)[1]).toMatchObject({ reception_attachment_ids: [90] });
  });

  it('올리는 스크립트가 없으면 고른 사진을 모두 못 올린 것으로 센다', async () => {
    const did = await same({ html: openVisit, replies: { [DONE]: SAVED } }, async (screen) => {
      fill(screen, ['하나'], ['둘', '셋']);
      await screen.press(AGAIN);
      noteMessage(screen);
    });
    expect(messages(did)[0]).toContain('사진 3장을');
  });

  it.each<[string, Reply, string]>([
    ['거절(400)', () => json({ success: false, error: '접수할 수 없습니다.' }, 400), '접수할 수 없습니다.'],
    ['끊김', () => cut, '인터넷 연결을 확인해 주세요.'],
  ])('접수가 %s 이면 완료는 두 번 하지 않고 접수만 다시 한다', async (_name, reply, text) => {
    const did = await same({ html: openVisit, replies: { [DONE]: SAVED, [REGISTER]: reply } }, async (screen) => {
      fill(screen);
      await screen.press(AGAIN);
      noteMessage(screen);
      screen.look('멈춤');
      vi.spyOn(Date, 'now').mockReturnValue(NOW + 1);
      await screen.press(AGAIN);
      screen.write(`${LEFT} textarea`, '서랍 처짐');
      await screen.press(AGAIN);
    });
    expect(messages(did)).toEqual([`처리한 내용은 올렸지만 다시 접수하지 못했습니다. 아래 단추를 한 번 더 눌러 주세요. (${text})`]);
    expect(keysOf(did)).toEqual([`asleft-done-7-${NOW}`, `asleft-reg-7-${NOW}`, `asleft-reg-7-${NOW}`, `asleft-reg-7-${NOW + 1}`]);
  });

  it('보내는 동안 칸을 잠그고 두 번 보내지 않는다. 떠난 뒤 답이 와도 목록으로 돌아간다', async () => {
    let wait = delayed();
    const did = await same({ html: openVisit, replies: { [DONE]: () => wait.reply, [REGISTER]: REGISTERED } }, async (screen) => {
      wait = delayed();
      uploads(screen, uploaded(60));
      fill(screen, ['하나']);
      await screen.press(AGAIN);
      screen.look('보내는 중');
      screen.did.push(['잠김', screen.find<HTMLTextAreaElement>(`${NEW} textarea`).readOnly, screen.find<HTMLInputElement>(`${LEFT} [data-asdone-file]`).disabled]);
      screen.find<HTMLButtonElement>(AGAIN).disabled = false;
      await screen.press(AGAIN);
      await screen.comeBack();
      wait.send(json({ success: true, data: { log_id: 30 } }));
    });
    expect(only(did, '잠김')).toEqual([[true, true]]);
    expect(only(did, 'fetch')).toHaveLength(2);
    expect(only(did, 'assign')).toEqual([[BACK]]);
  });
});
