import { describe, expect, it } from 'vitest';
import { useHandClock } from '../ship_board/watched';
import type { Watch } from '../ship_board/watched';
import type { Reply } from '../support/server';
import { cut, delayed, json, page } from '../support/server';
import { SAVE, inTurn, last, screenWith, setupScene, type, write } from './scenes';

useHandClock();

const save = (watch: Watch): Promise<void> => watch.press('#btn-save-settings');
const saved = (version?: unknown): Reply => () => json({ success: true, data: { version } });

function statusOf(html: string | undefined): [string, string] {
  const holder = document.createElement('div');
  holder.innerHTML = html ?? '';
  const status = holder.querySelector('#save-status');
  return [status?.textContent ?? '', status?.className ?? ''];
}

const RED = 'ms-2 small text-muted text-danger';
const GREEN = 'ms-2 small text-muted text-success';

/** 칸마다 앞뒤에 빈칸을 둔 화면. */
const filled = (): string => screenWith((screen) => {
  write(screen, '#list-construction_time input', ' 10:00 ');
  write(screen, '.setting-dm-name', ' 홍길동 ');
  write(screen, '.setting-dm-en', ' HONG ');
  write(screen, '.setting-dm-phone', ' 010-0000-0001 ');
  write(screen, '.setting-mm-name', '김철수');
  write(screen, '.setting-mm-phone', '010-0000-0002');
  write(screen, '.setting-mm-sort', '3');
  write(screen, '#list-site_extra input', '<가짜> "주소"');
  write(screen, '#list-orderer_options input', '가짜발주사');
  write(screen, '.setting-worker-name', '이영희');
  write(screen, '.setting-worker-capacity', '25');
  write(screen, '.setting-worker-off-dates', '2026-05-03, 2026-05-04,2026-05-03');
  write(screen, '.setting-worker-phone', '010-0000-0003');
  write(screen, '#list-as_technicians input', '홍길동');
  write(screen, '.setting-sep-name', '가짜외주팀');
  screen.querySelector('.separate-installer-row input[value="partner"]')?.setAttribute('checked', '');
});

describe('저장할 때 보내는 것', () => {
  it('모든 목록을 읽어 판 번호와 함께 보낸다', async () => {
    const { requests, calls } = await setupScene({
      markup: filled(), answers: (server) => server.on(SAVE, saved(8)), act: save,
    });
    expect(last(requests)?.body).toEqual({
      construction_time: ['10:00'],
      drawing_managers: [{ name: '홍길동', english_name: 'HONG', phone: '010-0000-0001' }],
      measurement_managers: [{ name: '김철수', phone: '010-0000-0002', sort_order: 3 }],
      site_extra: ['<가짜> "주소"'],
      construction_workers: [{ name: '이영희', capacity: 25, off_dates: ['2026-05-03', '2026-05-04'], phone: '010-0000-0003' }],
      as_technicians: ['홍길동'],
      orderer_options: ['가짜발주사'],
      separate_installers: [{ name: '가짜외주팀', kind: 'partner' }],
      settings_version: 7,
    });
    expect(last(calls)?.slice(0, 6)).toEqual(['fetch', '/api/erp/shipment-settings', 'POST', undefined, false, {
      'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest', 'If-Match': '7',
    }]);
  });

  it('이름이 빈 줄은 보내지 않고, 빈 목록은 빈 채로 보낸다', async () => {
    const { requests } = await setupScene({ answers: (server) => server.on(SAVE, saved(8)), act: save });
    expect(last(requests)?.body).toEqual({
      construction_time: [], drawing_managers: [], measurement_managers: [], site_extra: [], construction_workers: [],
      as_technicians: [], orderer_options: [], separate_installers: [], settings_version: 7,
    });
  });

  it('같은 이름은 AS 기사와 발주사에서만 하나로 줄인다', async () => {
    const { requests } = await setupScene({
      markup: filled(),
      answers: (server) => server.on(SAVE, saved(8)),
      act: async (watch) => {
        for (const [key, value] of [['as_technicians', '홍길동'], ['orderer_options', ' 가짜발주사 '], ['construction_time', '10:00']]) {
          await watch.press(`.btn-add-setting[data-key="${key}"]`);
          type(watch, `#list-${key} li:last-child input`, value ?? '');
        }
        await save(watch);
      },
    });
    expect(last(requests)?.body).toMatchObject({
      as_technicians: ['홍길동'], orderer_options: ['가짜발주사'], construction_time: ['10:00', '10:00'],
    });
  });

  it.each([['', null, 999], ['0', 0, 999], ['12', 12, 12], ['2.7', 2, 2], ['-4', -4, -4]])(
    '자수와 순서 칸에 "%s" 를 적으면 %s 와 %s 로 보낸다', async (typed, capacity, sortOrder) => {
      const { requests } = await setupScene({
        markup: filled(),
        answers: (server) => server.on(SAVE, saved(8)),
        act: async (watch) => {
          type(watch, '.setting-worker-capacity', typed);
          type(watch, '.setting-mm-sort', typed);
          await save(watch);
        },
      });
      expect(last(requests)?.body).toMatchObject({
        construction_workers: [{ capacity }], measurement_managers: [{ sort_order: sortOrder }],
      });
    });

  it('종류를 고르지 않은 별도 시공은 빈 종류로 보내고, 고르면 고른 값으로 보낸다', async () => {
    const { requests } = await setupScene({
      markup: screenWith((screen) => {
        write(screen, '.setting-sep-name', '가짜외주팀');
        screen.querySelectorAll('.separate-installer-row input[type="radio"]').forEach((radio) => radio.removeAttribute('checked'));
      }),
      answers: (server) => server.on(SAVE, saved()),
      act: async (watch) => {
        await save(watch);
        watch.find<HTMLInputElement>('.separate-installer-row input[value="outsource"]').checked = true;
        await save(watch);
      },
    });
    const kinds = requests.slice(1).map((sent) => sent.body);
    expect(kinds).toMatchObject([{ separate_installers: [{ kind: '' }] }, { separate_installers: [{ kind: 'outsource' }] }]);
  });

  it('화면에 없는 목록은 아예 보내지 않는다. 앞의 네 목록만 빈 채로 간다', async () => {
    const { requests } = await setupScene({
      markup: screenWith((screen) => screen.querySelectorAll('[id^="list-"]').forEach((list) => list.remove())),
      answers: (server) => server.on(SAVE, saved(8)),
      act: save,
    });
    expect(last(requests)?.body).toEqual({
      construction_time: [], drawing_managers: [], measurement_managers: [], site_extra: [], settings_version: 7,
    });
  });
});

describe('저장한 뒤', () => {
  it('받은 판 번호로 다음 저장을 보낸다. 번호가 없거나 숫자가 아니면 하나 올린다', async () => {
    const { requests, html, steps } = await setupScene({
      answers: (server) => server.on(SAVE, inTurn(saved(20), saved(), saved('30'), () => json({ success: true }))),
      act: async (watch) => { for (let i = 0; i < 5; i += 1) await save(watch); },
    });
    expect(requests.slice(1).map((sent) => sent.body)).toMatchObject([7, 20, 21, 22, 23].map((version) => ({ settings_version: version })));
    expect(html).toContain('data-settings-version="24"');
    expect(statusOf(last(steps))).toEqual(['저장되었습니다.', GREEN]);
  });

  it.each([['', 0], ['가나다', 0], ['5', 5]])('화면의 판 번호가 "%s" 이면 %i 로 보낸다', async (written, version) => {
    const { requests } = await setupScene({
      markup: screenWith((screen) => screen.setAttribute('data-settings-version', written)),
      answers: (server) => server.on(SAVE, saved(8)),
      act: save,
    });
    expect(last(requests)?.body).toMatchObject({ settings_version: version });
  });

  it.each<[string, Reply, string]>([
    ['판 번호가 어긋남', () => json({ success: false, error: '서버가 준 글' }, 409), '다른 사용자가 먼저 저장했습니다. 새로고침 후 다시 시도하세요.'],
    ['까닭이 있는 거절', () => json({ success: false, error: '이름이 겹칩니다', message: '다른 글' }, 400), '이름이 겹칩니다'],
    ['안내 글만 있는 거절', () => json({ message: '권한이 없습니다' }, 403), '권한이 없습니다'],
    ['까닭이 없는 거절', () => json({ success: false }, 500), '저장 실패'],
    ['200 인데 실패', () => json({ success: false, error: '못 넣음' }), '못 넣음'],
    ['200 이 아닌데 성공', () => json({ success: true }, 500), '저장 실패'],
    ['빈 답', () => json(null), '저장 실패'],
    ['로그인 화면', () => page(200), '오류가 발생했습니다.'],
    ['서버 오류 화면', () => page(500), '오류가 발생했습니다.'],
    ['인터넷 끊김', () => cut, '오류가 발생했습니다.'],
  ])('%s: 까닭을 빨갛게 적고, 다시 누르면 같은 판 번호로 보낸다', async (_, refusal, text) => {
    const { requests, steps } = await setupScene({
      answers: (server) => server.on(SAVE, inTurn(refusal, saved(8))),
      act: async (watch) => { await save(watch); await save(watch); },
    });
    expect(statusOf(steps[1])).toEqual([text, RED]);
    expect(statusOf(steps[2])).toEqual(['저장되었습니다.', GREEN]);
    expect(requests.slice(1).map((sent) => sent.body)).toMatchObject([{ settings_version: 7 }, { settings_version: 7 }]);
  });

  it('답이 오기 전에 두 번 누르면 같은 판 번호로 두 번 나가고, 늦게 온 답의 글이 남는다', async () => {
    let waiting: ReturnType<typeof delayed>[] = [];
    const { requests, steps } = await setupScene({
      answers: (server) => {
        waiting = [delayed(), delayed()];
        server.on(SAVE, inTurn(...waiting.map(({ reply }) => () => reply)));
      },
      act: async (watch) => {
        await save(watch);
        await save(watch);
        await watch.step(() => waiting[0]?.send(json({ success: true, data: { version: 8 } })));
        await watch.step(() => waiting[1]?.send(json({ success: false }, 409)));
      },
    });
    expect(requests.slice(1).map((sent) => sent.body)).toMatchObject([{ settings_version: 7 }, { settings_version: 7 }]);
    expect(steps.slice(1).map((html) => statusOf(html)[0])).toEqual([
      '저장 중...', '저장 중...', '저장되었습니다.', '다른 사용자가 먼저 저장했습니다. 새로고침 후 다시 시도하세요.',
    ]);
  });
});
