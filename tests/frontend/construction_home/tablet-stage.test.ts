import { expect, test } from 'vitest';
import { need } from '../support/screen';
import { expectSame } from './tablet-support';

const STAGE = '[data-cwork-stage-img]';
const sheet = (index: number): string => `[data-cwork-panel="12"] [data-cwork-sheet-idx="${index}"]`;

test('큰 도면을 누르면 지금 보이는 장을 사진 창으로 연다', async () => {
  const { opened, prevented } = await expectSame(async (world) => {
    await world.tap(STAGE);
    await world.tap(sheet(2));
    await world.tap(STAGE);
  });
  expect(opened).toEqual(['/view/12/0', '/view/12/2']);
  expect(prevented).toEqual([true, true, true]);
});

test.each([['Enter', true], [' ', true], ['a', false], ['Tab', false]])('큰 도면에서 "%s" 키를 누르면 여는지: %s', async (key, opens) => {
  const { opened, prevented } = await expectSame(async (world) => {
    await world.key(STAGE, key);
    await world.key('.foms-cwork-card', key);
  });
  expect(opened).toEqual(opens ? ['/view/12/0'] : []);
  expect(prevented).toEqual([opens, false]);
});

test.each(['', '7', '-1', '모름', '1장'])('기억한 장 번호가 "%s" 이어도 옛 화면과 같은 장을 연다', async (index) => {
  const { opened } = await expectSame(async (world) => {
    need(world.root, STAGE).setAttribute('data-cwork-active-idx', index);
    await world.tap(STAGE);
  });
  expect(opened).toEqual([index === '1장' ? '/view/12/1' : '/view/12/0']);
});

test('장 단추를 누르면 큰 도면이 원본으로 바뀌고 그 단추만 켜진다', async () => {
  await expectSame(async (world) => {
    await world.tap(sheet(2));
    const stage = need(world.root, STAGE);
    expect([stage.getAttribute('src'), stage.getAttribute('alt')]).toEqual(['/view/12/2', '입면']);
    expect(Array.from(world.root.querySelectorAll('.foms-cwork-sheet-chip.is-active'), (chip) => chip.textContent)).toEqual(['입면']);
    world.keep();
    await world.tap(sheet(1));
    expect(stage.getAttribute('alt')).toBe('도면');
  });
});

test.each<[string, (root: HTMLElement) => void]>([
  ['원본 주소가 빈 그림', (root) => need(root, '[data-foms-erp-attachment-view-url="/view/12/2"]').setAttribute('data-foms-erp-attachment-view-url', '')],
  ['주소가 하나도 없는 그림', (root) => {
    const image = need(root, '[data-foms-erp-attachment-view-url="/view/12/2"]');
    image.setAttribute('data-foms-erp-attachment-view-url', '');
    image.removeAttribute('src');
  }],
  ['그림보다 많은 단추', (root) => need(root, sheet(2)).setAttribute('data-cwork-sheet-idx', '9')],
  ['번호가 없는 단추', (root) => need(root, sheet(2)).setAttribute('data-cwork-sheet-idx', '')],
  ['큰 도면이 없는 칸', (root) => need(root, STAGE).remove()],
  ['그림이 없는 갤러리', (root) => { need(root, '[data-cwork-panel="12"] .foms-cwork-drawings').innerHTML = ''; }],
])('어긋난 화면에서도 옛 화면과 똑같이 움직인다: %s', async (_, prepare) => {
  await expectSame(async (world) => {
    const chips = world.root.querySelectorAll('.foms-cwork-sheet-chip');
    chips[2]?.setAttribute('data-last', '');
    await world.tap('[data-last]');
    if (world.root.querySelector(STAGE)) await world.tap(STAGE);
  }, { prepare });
});

test('사진 창 스크립트가 없으면 그림을 눌러도 아무 일이 없다', async () => {
  const { opened } = await expectSame(async (world) => { await world.tap(STAGE); }, { withoutGallery: true });
  expect(opened).toEqual([]);
});

test('나갔다 돌아온 화면에서도 한 번 누르면 한 번만 열린다', async () => {
  const { opened } = await expectSame(async (world) => {
    await world.leave();
    await world.comeBack();
    await world.tap(STAGE);
  });
  expect(opened).toEqual(['/view/12/0']);
});
