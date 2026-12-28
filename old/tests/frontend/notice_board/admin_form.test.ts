/** 공지 쓰기 · 고치기. 옛 파일과 새 파일에 같은 일을 시키고 화면 · 보낸 요청 · 맡아 둔 글이 같은지 본다. */
import { expect, it, vi } from 'vitest';
import { BAD, cut, good, json, NEW_KEY, OPTIONS, photo, play, same, START, useFormScreen, type Player, type Which } from './form_player';

const NOTICE = {
  id: 7, title: '배송 <안내>', body: '첫 줄\n둘째 줄', display_mode: 'LIST', pinned: true,
  audience: { staff_all: false, staff_teams: ['CS', 'OLD'], partner_all: false, partner_org_ids: [12, 3] },
  starts_at: '2026-12-11T09:00', ends_at: '2026-12-12T09:00', images: [photo('a.jpg'), photo('b.jpg')],
};

const chip = (kind: string, value?: string): string => `[data-audience-chip="${kind}"]${value ? `[data-value="${value}"]` : ''}`;

/** 저장할 수 있을 만큼 채운다. */
async function fill(player: Player): Promise<void> {
  await player.write('title', '  새 소식  ');
  await player.click(chip('staff-all'));
}

useFormScreen();

it('받는 쪽 단추를 누를 때마다 눌린 표시와 사람 수가 옛것과 같다', async () => {
  const drawn = await same({}, async (player) => {
    for (const [kind, value] of [
      ['team', 'CS'], ['team', 'SALES'], ['team', 'CS'], ['org', '12'], ['org', '3'], ['staff-all'], ['partner-all'],
      ['team', 'CS'], ['partner-all'], ['partner-all'], ['org', '3'], ['org', '3'], ['staff-all'], ['staff-all'], ['org', '3'],
    ] as const) await player.click(chip(kind, value));
  });
  for (const text of ['받는 사람 4명 · 본사 4명 · 협력사 0명', '받는 사람 14명 · 본사 9명 · 협력사 5명', '받는 쪽을 골라 주세요.', '협력사 3', 'FOMS 협력사']) {
    expect(drawn).toContain(text);
  }
});

it.each([
  ['빈 답', {}],
  ['내용 없음', null],
  ['모두 비었음', { teams: null, partners: [], counts: null }],
  ['수가 이상함', { ...OPTIONS, counts: { staff_all: '글', by_team: null, partner_all: null } }],
])('받는 쪽 목록이 모자라도 옛것과 같다 (%s)', async (_name, data) => {
  await same({ notice: NOTICE, mode: 'edit', options: good(data) }, async (player) => {
    await player.click(chip('staff-all'));
    await player.click(chip('partner-all'));
  });
});

it.each(BAD)('받는 쪽 목록을 못 받으면 까닭을 옛것과 같게 보인다 (%s)', async (_name, options) => {
  expect(await same({ options })).toContain('받는 쪽 목록을 불러오지 못했어요.');
});

it('쓰는 대로 휴대폰 미리보기가 옛것과 같게 바뀐다', async () => {
  const drawn = await same({}, async (player) => {
    await player.write('title', '  <b>제목</b> ');
    await player.write('body', ' 줄\n둘 ');
    await player.check('[data-notice-field="pinned"]');
    await player.check('[data-notice-field="display_mode"][value="LIST"]');
    await player.write('title', '   ');
    await player.check('[data-notice-field="display_mode"][value="POPUP"]');
    await player.check('[data-notice-field="display_mode"][value="POPUP"]', false);
  });
  expect(drawn).toContain('창은 안 뜨고, 공지사항 목록 맨 위(고정이면)나 새 글 자리에 보여요.');
});

it.each([
  ['다 있음', NOTICE],
  ['빈 칸이 많음', { id: 8, title: null, audience: null, images: null, display_mode: '' }],
  ['모르는 방식', { id: 9, title: '글', display_mode: 'NEW', audience: { staff_all: 1, partner_all: true } }],
  ['번호 없음', { title: '안 채움' }],
  ['읽을 수 없음', '{글'],
  ['빈 글', ''],
  ['null', 'null'],
])('고칠 공지를 옛것과 같게 채운다 (%s)', async (_name, notice) => {
  await same({ mode: 'edit', notice });
});

it('새 공지를 저장하면 같은 요청을 보내고 목록으로 간다', async () => {
  const drawn = await same({}, async (player) => {
    await fill(player);
    await player.write('body', ' 내용 ');
    await player.click(chip('org', '12'));
    await player.click(chip('org', '3'));
    await player.submit(good({ id: 1 }));
    await player.leave();
    await player.submit();
  });
  expect(drawn).toContain('"요청","POST","/api/admin/notices"');
  expect(drawn).toContain('공지를 올렸어요.');
  expect(drawn).toContain('partner_org_ids\\":[3,12]');
});

it('고친 공지는 그 번호로 저장한다', async () => {
  const drawn = await same({ mode: 'edit', notice: NOTICE }, async (player) => {
    await player.write('title', '고친 제목');
    await player.submit(good(null));
  });
  expect(drawn).toContain('"요청","PUT","/api/admin/notices/7"');
  expect(drawn).toContain('고친 내용을 저장했어요.');
});

it.each([['적혀 있음', '/other/api', '/other'], ['비었음', '', '']])('보낼 주소와 돌아갈 주소는 화면에 적힌 대로 쓴다 (%s)', async (_name, api, home) => {
  const before = (): void => {
    const root = document.querySelector('[data-notice-form]');
    root?.setAttribute('data-api-url', api);
    root?.setAttribute('data-page-base', home);
  };
  const drawn = await same({ mode: 'edit', notice: NOTICE, before }, (player) => player.submit(good(null)));
  expect(drawn).toContain(`"요청","PUT","${api || '/api/admin/notices'}/7"`);
  expect(drawn).toContain(`"${home || '/admin/notices'}"]`);
});

it.each(BAD)('저장하지 못하면 까닭을 보이고 단추를 다시 살린다 (%s)', async (_name, reply) => {
  const drawn = await same({}, async (player) => {
    await fill(player);
    await player.submit(reply);
    await player.submit(good({}));
  });
  expect(drawn).toContain('alert-danger');
  expect(drawn).toContain('공지를 올렸어요.');
});

it('저장하는 동안 다시 눌러도 한 번만 보낸다', async () => {
  const drawn = await same({}, async (player) => {
    await fill(player);
    let answer: (response: Response) => void = () => undefined;
    await player.submit(() => new Promise((resolve) => { answer = resolve; }));
    await player.submit();
    answer(new Response(JSON.stringify({ success: true })));
    await player.wait('답이 옴');
  });
  expect(drawn.split('"요청","POST"')).toHaveLength(2);
});

it('모자란 칸이 있으면 보내지 않고 같은 글로 알린다', async () => {
  const drawn = await same({}, async (player) => {
    await player.submit();
    await player.write('title', '가'.repeat(201));
    await player.submit();
    await player.write('title', '가'.repeat(200));
    await player.submit();
    await player.click(chip('partner-all'));
    await player.write('starts_at', '2026-12-11T09:00');
    await player.write('ends_at', '2026-12-11T09:00');
    await player.submit();
    await player.write('ends_at', '2026-12-11T08:59');
    await player.submit();
    await player.write('ends_at', '2026-12-11T09:01');
    await player.submit(good({}));
  });
  for (const text of ['제목을 써 주세요.', '제목은 200자까지 쓸 수 있어요.', '받는 쪽을 하나 이상 골라 주세요.', '끝 시각은 시작 시각보다 뒤여야 해요.']) {
    expect(drawn).toContain(text);
  }
  expect(drawn.split('"요청","POST"')).toHaveLength(2);
});

it.each<[Which, Which]>([['old', 'new'], ['new', 'old'], ['new', 'new']])('쓰다 만 글을 %s 화면이 맡기면 %s 화면이 되살린다', async (first, next) => {
  const write = async (player: Player): Promise<void> => {
    await fill(player);
    await player.write('body', '쓰던 글');
    await player.click(chip('org', '12'));
    await player.check('[data-notice-field="display_mode"][value="LIST"]');
    await player.click('[data-image-action="right"]');
    await player.leave();
  };
  const setup = { notice: { images: [photo('a.jpg'), photo('b.jpg')] } };
  await play('old', setup, write);
  const expected = await play('old', {}, async () => undefined);
  window.sessionStorage.clear();
  await play(first, setup, write);
  const back = await play(next, {}, async () => undefined);
  expect(back.log).toEqual(expected.log);
  expect(back.find<HTMLTextAreaElement>('[data-notice-field="body"]').value).toBe('쓰던 글');
  expect(back.find('[data-notice-message]').textContent).toBe('쓰던 내용을 되살렸어요. 확인한 뒤 저장해 주세요.');
});

const keep = (key: string, at: unknown, data: unknown) => (): void => window.sessionStorage.setItem(key, JSON.stringify({ at, data }));
const HALF_HOUR = 30 * 60 * 1000;

it.each([
  ['30분에서 조금 모자람', keep(NEW_KEY, START.getTime() - HALF_HOUR + 1, { title: '맡긴 글' }), true],
  ['꼭 30분', keep(NEW_KEY, START.getTime() - HALF_HOUR, { title: '맡긴 글' }), false],
  ['때를 모름', keep(NEW_KEY, '글', { title: '맡긴 글' }), false],
  ['내용 없음', keep(NEW_KEY, START.getTime(), null), false],
  ['다른 공지의 글', keep('foms-notice-draft:7', START.getTime(), { title: '맡긴 글' }), false],
  ['읽을 수 없음', () => window.sessionStorage.setItem(NEW_KEY, '{글'), false],
])('맡긴 글을 되살릴지 옛것과 같게 가른다 (%s)', async (_name, before, isBack) => {
  expect((await same({ before })).includes('쓰던 내용을 되살렸어요.')).toBe(isBack);
});

it('고치던 글은 그 공지에만 되살린다', async () => {
  const before = keep('foms-notice-draft:7', START.getTime(), { title: '고치던 글', images: [] });
  const drawn = await same({ mode: 'edit', notice: NOTICE, before }, (player) => player.submit(json({}, 500)));
  expect(drawn).toContain('고치던 글');
});

it('맡기는 때가 옛것과 같다', async () => {
  await same({}, async (player) => {
    const title = player.find<HTMLInputElement>('[data-notice-field="title"]');
    title.value = '하나';
    await player.turnTo('visible');
    await player.turnTo('hidden');
    title.value = '둘';
    await player.leave();
    title.value = '셋';
    await player.click('[data-images-drop]');
    vi.setSystemTime(START.getTime() + 5000);
    await player.write('title', ' ');
    await player.click(chip('team', 'CS'));
    await player.click(chip('team', 'CS'));
    await player.write('body', ' \n ');
  });
});

it('목록으로 돌아가는 링크를 누르면 맡긴 글을 지우고 더 적지 않는다', async () => {
  await same({}, async (player) => {
    await fill(player);
    expect(window.sessionStorage.getItem(NEW_KEY)).not.toBeNull();
    // Jinja 를 걷어 낸 화면이라 주소가 비었지만 링크인 것은 같다.
    await player.click('.foms-notice-back');
    await player.write('title', '더 쓴 글');
    await player.leave();
    expect(window.sessionStorage.getItem(NEW_KEY)).toBeNull();
  });
});

it('저장소가 막혀 있어도 쓰고 저장할 수 있다', async () => {
  window.sessionStorage.clear();
  const store = vi.spyOn(window, 'sessionStorage', 'get').mockImplementation(() => { throw new Error('막힘'); });
  const steps = async (player: Player): Promise<void> => {
    await fill(player);
    await player.submit(cut);
    await player.submit(good({}));
  };
  const old = await play('old', {}, steps);
  const made = await play('new', {}, steps);
  expect(made.log).toEqual(old.log);
  expect(made.place.href).toBe('/admin/notices');
  store.mockRestore();
});
