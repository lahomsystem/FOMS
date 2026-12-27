/** 공지에 붙이는 사진 칸. 옛 파일과 새 파일에 같은 사진을 주고 화면과 보낸 요청이 같은지 본다. */
import { expect, it } from 'vitest';
import { BAD, file, good, json, photo, same, useFormScreen } from './form_player';

const MAX_BYTES = 15 * 1024 * 1024;
const WITH_PHOTOS = { mode: 'edit' as const, notice: { id: 7, title: '글', audience: { staff_all: true }, images: ['a', 'b', 'c'].map(photo) } };
const act = (action: string, index: number): string => `[data-image-action="${action}"][data-image-index="${index}"]`;

useFormScreen();

it('여러 장을 고르면 한 장씩 차례로 올린다', async () => {
  const drawn = await same({}, async (player) => {
    await player.pick([file('가 <1>.jpg', 'image/jpeg'), file('나.HEIC')], good(photo('a')), good(photo('b')));
    await player.pick([]);
    await player.leave();
  });
  expect(drawn).toContain('사진을 올리는 중이에요…');
  expect(drawn).toContain('사진을 올렸어요. 저장을 눌러야 공지에 붙어요.');
  expect(drawn).toContain('2 / 3');
});

it('끌어 놓아도 고른 것과 같다', async () => {
  await same({}, async (player) => {
    await player.drag('dragenter');
    await player.drag('dragleave');
    await player.drag('dragover');
    await player.drag('drop', [file('a.png')], good(photo('a')));
    await player.drag('drop');
  });
});

it('받지 않을 사진은 까닭을 한 번씩만 알린다', async () => {
  const drawn = await same({}, async (player) => {
    await player.pick([file('글.txt', 'text/plain'), file('글.txt', 'text/plain'), file('큰.jpg', '', MAX_BYTES + 1)]);
    await player.pick(
      [file('꼭 맞음.jpg', '', MAX_BYTES), file('확장자 없음', 'image/gif'), file('c.webp'), file('d.jpg'), file('e.jpg')],
      good(photo('a')), good(photo('b')), good(photo('c')),
    );
    await player.pick([file('f.jpg')]);
  });
  expect(drawn).toContain('글.txt: JPG · PNG · WEBP · HEIC 사진만 올릴 수 있어요. 큰.jpg: 한 장에 15MB 까지 올릴 수 있어요.');
  expect(drawn).toContain('사진은 3장까지 올릴 수 있어요.');
  expect(drawn).toContain('is-full');
});

it.each([...BAD, ['사진 값 없음', json({ success: true })] as const])('못 올린 사진은 빼고 까닭을 보인다 (%s)', async (_name, reply) => {
  const drawn = await same({}, (player) => player.pick([file('a.jpg'), file('b.jpg')], reply, good(photo('b'))));
  expect(drawn).toContain('a.jpg: ');
  expect(drawn).toContain('is-error');
});

it('올리는 동안에는 저장하지 않고, 다른 사진은 빼거나 옮길 수 있다', async () => {
  const notice = { ...WITH_PHOTOS.notice, images: ['a', 'b'].map(photo) };
  const drawn = await same({ mode: 'edit', notice }, async (player) => {
    let answer: (response: Response) => void = () => undefined;
    await player.pick([file('c.jpg')], () => new Promise((resolve) => { answer = resolve; }));
    await player.submit();
    await player.click(act('right', 0));
    await player.click(act('remove', 0));
    answer(new Response(JSON.stringify({ success: true, data: photo('c') })));
    await player.wait('답이 옴');
    await player.submit(good({}));
  });
  expect(drawn).toContain('사진을 올리는 중이에요. 다 올라간 뒤 저장해 주세요.');
  expect(drawn.split('"요청","PUT"')).toHaveLength(2);
});

it('차례를 바꾸고 뺀 대로 저장한다', async () => {
  const drawn = await same(WITH_PHOTOS, async (player) => {
    await player.click(act('left', 2));
    await player.click(act('right', 0));
    await player.click(act('remove', 1));
    await player.submit(good({}));
  });
  expect(drawn).toContain('사진을 뺐어요. 저장을 눌러야 반영돼요.');
  // 보는 주소와 모르는 값은 저장할 때 보내지 않는다.
  const sent = drawn.slice(drawn.indexOf('"요청","PUT"')).split(']')[0];
  expect(sent).not.toContain('preview_url');
});

it('맨 끝 사진을 더 옮기라고 하거나 없는 자리를 가리키면 그대로 둔다', async () => {
  await same(WITH_PHOTOS, async (player) => {
    for (const [action, index] of [['left', '0'], ['right', '2'], ['remove', '9']] as const) {
      const button = player.find<HTMLButtonElement>('[data-image-action="remove"]');
      button.setAttribute('data-image-action', action);
      button.setAttribute('data-image-index', index);
      await player.click(`[data-image-action="${action}"][data-image-index="${index}"]`);
      button.setAttribute('data-image-action', 'remove');
      button.setAttribute('data-image-index', '0');
    }
  });
});

it('저장된 사진 가운데 보일 수 없는 것과 넘치는 것은 뺀다', async () => {
  const images = [null, { key: 'x' }, { ...photo('d'), thumb_url: '' }, ...['a', 'b', 'c', 'e'].map(photo)];
  await same({ mode: 'edit', notice: { id: 7, images } });
});

it('사진 줄 스크립트가 없으면 미리보기의 사진 자리를 감춘다', async () => {
  await same({ ...WITH_PHOTOS, hasGallery: false });
});
