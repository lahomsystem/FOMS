/** 수정 요청할 도면을 고르는 창이 옛 스크립트와 같은지 본다. */
import { afterEach, describe, expect, test, vi } from 'vitest';
import { clean, onlyNew, same, type Page } from './d3a-both';

afterEach(() => {
  vi.restoreAllMocks();
  clean();
});

const REVISION = `
  <textarea id="drawing-revision-note"></textarea><div id="erpDrawingRevisionModal"></div>
  <div id="drawing-revision-target-cards"></div><select id="drawing-revision-target-key"></select><p id="drawing-revision-target-help"></p>
  <div id="drawing-revision-preview-stage"></div><b id="drawing-revision-preview-label"></b><button id="drawing-revision-preview-expand"></button>`;

describe('고칠 도면 고르기', () => {
  const FILES = [{ key: 'k/1.jpg', filename: '가"<1>.jpg' }, { key: 'k/2 &.pdf', filename: '', view_url: '/v/2' }, null, { key: 'k/3', filename: '다.png', view_url: '/v/3', download_url: '/d/3' }, { filename: '주소없음.jpg' }];
  const give = (page: Page, files: unknown, id = 5) => Object.assign(page.value('__drawingCurrentFilesByOrder') as object, { [id]: files });
  const expand = () => document.getElementById('drawing-revision-preview-expand')?.click();

  test('여러 장이면 카드로 늘어놓고 고르면 크게 보인다', async () => {
    const { shots, seen: opened } = await same(REVISION, (page, shot) => {
      expand();
      give(page, FILES);
      page.call('openRevisionRequestModal', 5);
      shot();
      for (const key of ['k/2 &.pdf', 'k/3', '', 'k/1.jpg', '없음', null]) {
        page.call('selectDrawingTargetByCard', 'revision', key);
        shot();
        expand();
      }
      page.call('selectDrawingTargetByCard', '다른 일', 'k/3');
      const select = document.querySelector<HTMLSelectElement>('#drawing-revision-target-key');
      if (select) select.value = 'k/3';
      select?.onchange?.(new Event('change'));
      shot();
      // 고른 값만 바뀌고 미리보기는 그대로일 때는 보이던 도면을 연다.
      if (select) select.value = 'k/1.jpg';
      expand();
    });
    expect(opened[opened.length - 1]).toMatchObject(['크게 보기', {}, 1]);
    expect(new Set(shots.map((one) => JSON.stringify(one))).size).toBeGreaterThan(5);
  });

  test('한 장이면 미리 고르고, 없으면 없다고 적는다', async () => {
    for (const files of [[FILES[0]], [FILES[1]], [FILES[4]], [null], [], '이상한 값']) {
      await same(REVISION, (page) => {
        give(page, files);
        page.call('openRevisionRequestModal', 5);
        expand();
      });
    }
  });

  test('화면에 자리가 없어도 터지지 않는다', async () => {
    for (const id of ['target-cards', 'target-key', 'target-help', 'preview-stage', 'preview-label', 'preview-expand']) {
      await same(REVISION, (page) => {
        document.getElementById(`drawing-revision-${id}`)?.remove();
        Reflect.deleteProperty(window, 'erpReplaceThumbnailsWithPresigned');
        give(page, FILES);
        page.call('openRevisionRequestModal', 5);
        page.call('selectDrawingTargetByCard', 'revision', 'k/3');
        give(page, []);
        page.call('selectDrawingTargetByCard', 'revision', 'k/3');
      });
    }
  });

  test('도면 번호는 1부터 세고 크게 볼 때는 그림만 넘긴다', async () => {
    const { result, seen: opened } = await same('', (page) => {
      give(page, FILES);
      give(page, [FILES[1]], 6);
      for (const key of ['k/3', 'k/1.jpg', '없음', '']) page.call('openDrawingRevisionViewer', 5, key);
      page.call('openDrawingRevisionViewer', 6, '');
      Reflect.deleteProperty(window, 'GlobalImageViewer');
      page.call('openDrawingRevisionViewer', 5, 'k/3');
      return ['k/1.jpg', 'k/3', '없음', '', null].map((key) => page.call('getDrawingTargetNumber', 5, key));
    });
    expect(result).toEqual([1, 4, null, null, null]);
    expect(opened).toHaveLength(4);
  });

  test('화면을 갈아 끼우면 전체화면 단추는 옛것처럼 처음 것만 눌린다', async () => {
    const { seen: opened } = await same(REVISION, (page) => {
      give(page, [FILES[0], FILES[3]]);
      page.call('openRevisionRequestModal', 5);
      expand();
      page.swap(REVISION);
      page.call('openRevisionRequestModal', 5);
      expand();
    });
    expect(opened.filter((one) => Array.isArray(one) && one[0] === '크게 보기')).toHaveLength(1);
  });

  test('전체화면 단추에 이미 걸려 있으면 또 걸지 않는다', async () => {
    const page = await onlyNew(REVISION, {});
    const button = document.getElementById('drawing-revision-preview-expand');
    if (!button) throw new Error('단추가 없다');
    const bind = vi.spyOn(button, 'addEventListener');
    vi.resetModules();
    (await import('../../../frontend/order_detail/panel/attachments')).startDashboardAttachments();
    expect(bind).not.toHaveBeenCalled();
    expect(page.value('__DRAWING_REVISION_PREVIEW_EXPAND_BOUND')).toBe(true);
  });
});
