/** 주문 상세의 첨부와 담당자. 옛 스크립트와 새 코드가 같은 화면을 그리고 같은 일을 하는지 본다. */
import { expect, it } from 'vitest';
import { note, same } from './e4c-both';

const PHOTO = { id: 3, filename: `거실 "앞" '벽'.jpg`, file_type: 'image', view_url: '/files/3?a=1&b=2', small_url: '/small/3', thumbnail_view_url: '/thumb/3', download_url: '/down/3', key: 'k<3>', item_index: 0 };
const FILES = [
  PHOTO,
  { id: 4, filename: '영상.mp4', file_type: 'video', view_url: '/files/4', storage_key: 's4', item_index: 0 },
  { id: 5, filename: "견적's.pdf", file_type: 'file', view_url: "/files/o'5", download_url: 'https://example.test/5', item_index: 1 },
  { id: 6, filename: '방.PNG', file_type: 'FILE', thumbnail_view_url: '/thumb/6', item_index: '1' },
  { filename: null, file_type: null, view_url: 'javascript:alert(1)', item_index: null },
  { id: '8', filename: '주소 없음.heic', file_type: 'image' },
  { id: 9, file_type: 'video', thumbnail_view_url: '../thumb/9', item_index: 2 },
  { id: 10, filename: 'a.webp?x=1', view_url: './files/10', download_url: 'ftp://example.test/10', item_index: 1 },
];

const detail = (id: number, items = 3) => `<div id="order-detail-content-${id}" data-shell-loaded="1" data-attach-error="1" data-item-count="${items}">
  <span id="order-detail-attachments-count-${id}">…</span><div id="order-detail-attachments-slot-${id}">불러오는 중</div>
  ${Array.from({ length: items }, (_, idx) => `<div id="order-detail-item-attach-${id}-${idx}">불러오는 중</div>`).join('')}</div>`;

it('첨부 답을 꼴마다 읽는다', async () => {
  await same({}, ({ call }) => {
    for (const answer of [null, undefined, [], FILES, { attachments: FILES }, { success: true }, { success: true, attachments: null },
      { success: false, attachments: [PHOTO] }, { success: false, message: '권한이 없습니다' }, { success: false }, { attachments: 'x' }]) {
      call('parseAttachmentsPayload', answer);
    }
  });
});

it('그림인지와 열어도 되는 주소인지 가린다', async () => {
  await same({}, ({ call }) => {
    for (const file of [...FILES, {}, { filename: 'a.jpg.txt' }, { filename: 'b.heif' }, { file_type: 'IMAGE' }]) call('orderDetailIsImageFile', file);
    for (const url of ['', null, undefined, '  /a ', './a', '../a', 'a.jpg', 'HTTPS://example.test', 'http://example.test', 'javascript:alert(1)', 'data:image/png', '//example.test']) {
      call('sanitizeAttachmentUrl', url);
    }
  });
});

it('품목마다 실측 첨부 칸을 그린다', async () => {
  const told = await same({}, ({ call }) => {
    for (const files of [[], [PHOTO], [FILES[2]], FILES]) call('buildDwAttachPanelHtml', 7, 1, files);
  });
  expect(JSON.stringify(told)).toContain('연결된 실측 첨부 파일이 없습니다.');
});

it('첨부를 작은 그림으로 늘어놓는다', async () => {
  const told = await same({}, ({ call }) => {
    for (const files of [[], [PHOTO], FILES]) call('buildMainAttachThumbsHtml', 7, files);
  });
  expect(JSON.stringify(told)).toContain('<img src=\\"/small/3\\"');
});

const MANAGERS = [
  undefined, null, '', '홍길동', '홍길동, 김철수/이영희\n홍길동', '-', { name: '홍길동' }, { name: ' 홍길동 ', names: ['김철수', '홍길동', '이영희'] },
  { name: '홍길동', names: ['김철수'] }, { name: '홍길동,김철수', names: ['이영희', '홍길동'] }, { names: ['김철수'] }, { name: '홍길동', names: ['홍길동', '-', ' ', null] },
  { name: '홍길동', names: '홍길동' },
];

it('담당자를 주문 내용에서 찾는다', async () => {
  const told = await same({}, ({ call }) => {
    for (const given of [null, undefined, {}, { structured_data: null }]) call('resolveOrderRoleAssignees', given);
    for (const manager of MANAGERS) call('resolveOrderRoleAssignees', { structured_data: { parties: { manager } } });
    for (const ids of [[1, 2], ['3', 'x'], ['x'], [null], '12', []]) {
      call('resolveOrderRoleAssignees', { assignments: { sales_assignee_user_ids: ids, drawing_assignee_user_ids: ids }, parties: { manager: '홍길동' } });
    }
    for (const people of [[{ id: 1, name: '김철수' }, { id: 2 }], [{ id: 1 }, { id: 'x' }, {}, null, { id: null }], [{ name: ' ' }], '김철수', []]) {
      call('resolveOrderRoleAssignees', { drawing_assignees: people, assignments: { drawing_assignee_user_ids: [9] }, shipment: { drawing_manager: '이영희' } });
    }
    for (const shipment of [{ drawing_manager: ' 이영희 ', drawing_managers: ['김철수'] }, { drawing_managers: [' 김철수', '', null, '이영희'] }, { drawing_managers: '김철수' }]) {
      call('resolveOrderRoleAssignees', { shipment });
    }
    const sent = { measurement_assignee: '홍길동' };
    for (const payload of [{ role_assignees: sent }, { role_assignees: null }, { role_assignees: '홍길동' }, {}, null]) {
      call('resolveOrderRoleAssignees', { parties: { manager: '김철수' } }, payload);
    }
  });
  expect(told).toContainEqual(['resolveOrderRoleAssignees', { measurement_assignee: '홍길동, 김철수, 이영희', drawing_assignee: '-', construction_assignee: '-' }]);
});

it('시공자 이름을 겹치지 않게 모은다', async () => {
  await same({}, ({ call }) => {
    for (const workers of [null, '', '홍길동, 김철수，이영희、홍길동', [' 홍길동', { name: '김철수 ' }, { name: null }, {}, null, 12, '홍길동', ''], 7]) {
      call('erpNormalizeConstructionWorkerNames', workers);
      call('resolveOrderRoleAssignees', { shipment: { construction_workers: workers, construction_worker: '이영희' } });
    }
  });
});

it('담당 카드를 그린다', async () => {
  const roles = [null, undefined, {}, { measurement_assignee: `<b>"홍길동" & '김철수'</b>`, drawing_assignee: '이영희', construction_assignee: '' }];
  for (const escapeHtml of [undefined, (text: unknown) => `[${String(text)}]`]) {
    await same({ page: { escapeHtml } }, ({ call }) => { for (const one of roles) call('buildOrderRoleAssigneesHtml', one); });
  }
});

it('다시 열 때 새로 받도록 남은 표시를 지운다', async () => {
  const html = `<div id="order-detail-content-7" data-loaded="1" data-shell-loaded="1" data-attach-phase="done" data-attach-error="1" data-item-count="2" data-other="1"></div>
    <div id="mine-7" data-loaded="1"></div>`;
  await same({ html }, ({ call, shot }) => {
    const runtime = () => ({ cache: { 7: 1, 8: 1 }, cacheAt: { 7: 1, 8: 1 }, loadGen: { 7: 1, 8: 1 } });
    const kept = [runtime(), { ...runtime(), containerPrefix: 'mine-' }, { cache: null, cacheAt: 'x' }];
    call('invalidateOrderDetailRuntimeState', 0, kept[0]);
    call('invalidateOrderDetailRuntimeState', 7, null);
    shot('그대로');
    for (const one of [kept[1], kept[2], kept[0]]) {
      call('invalidateOrderDetailRuntimeState', 7, one);
      shot('지운 뒤');
    }
    call('invalidateOrderDetailRuntimeState', 99, runtime());
    call('resetOrderDetailContainerState', null);
    note('남은 것', structuredClone(kept));
  });
});

it('품목 그림을 크게 보기 창의 이름으로도 건다', async () => {
  const groups = { 7: [[PHOTO], null, []] };
  for (const page of [{ __orderDetailImageGroups: groups }, { __orderDetailImageGroups: groups, __drawingGatewayImageGroups: undefined }, {}]) {
    await same({ page }, ({ call }) => {
      call('registerOrderDetailDrawingViewerGroups', 7);
      call('registerOrderDetailDrawingViewerGroups', 8);
    });
  }
});

/** 늘어놓은 첨부를 하나씩 누르고, 자판으로도 누른다. */
function pressAll(): void {
  for (const thumb of document.querySelectorAll<HTMLElement>('.erp-attach-thumb, .outside')) {
    const inside = thumb.firstElementChild ?? thumb;
    note('막음', inside.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true })));
    for (const key of ['Enter', ' ', 'a']) note('막음', key, inside.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true })));
  }
}

it('첨부를 누르면 함께 넘겨 보거나 하나만 연다', async () => {
  const bare = '<div data-foms-attach-strip><div class="erp-attach-thumb" data-view-url=""></div><div class="erp-attach-thumb" data-view-url="/b" data-file-type="VIDEO"></div><div class="erp-attach-thumb">주소 없음</div></div>';
  const html = `<div id="many"></div><div id="one"></div>${bare}<div class="outside erp-attach-thumb" data-view-url="/x">밖</div>`;
  for (const page of [{}, { GlobalImageViewer: undefined }, { GlobalImageViewer: {} }, { GlobalImageViewer: undefined, openAttachmentPreviewModal: undefined }]) {
    const told = await same({ html, page }, ({ call }) => {
      for (const [id, files] of [['many', FILES], ['one', [PHOTO, FILES[2]]]] as const) {
        const box = document.getElementById(id);
        if (box) box.innerHTML = String(call('buildMainAttachThumbsHtml', 7, files));
      }
      pressAll();
    });
    if (!Object.keys(page).length) expect(told.filter((one) => Array.isArray(one) && one[0] === '크게 엶').length).toBeGreaterThan(3);
  }
});

it('첨부를 받아 개수와 칸을 채운다', async () => {
  for (const page of [{}, { __orderDetailImageGroups: { 7: [[], [], [], [PHOTO]] } }, { __drawingGatewayImageGroups: undefined }]) {
    for (const answer of [{ success: true, attachments: FILES }, { success: true, attachments: [] }, { success: false, message: '없음' }]) {
      const told = await same({ html: detail(7), page }, async ({ call, reply, shot }) => {
        void call('patchOrderDetailAttachments', 7, 3, 1);
        shot('받기 전');
        await reply(0, answer);
      });
      expect(JSON.stringify(told)).toContain('data-attach-phase=\\"done\\"');
    }
  }
});

it('채울 칸이 없어도 나머지를 채운다', async () => {
  await same({ html: '<div id="order-detail-content-7"></div>' }, async ({ call, reply }) => {
    void call('patchOrderDetailAttachments', 7, 2, 1);
    void call('patchOrderDetailAttachments', 8, 2, 1);
    await reply(0, FILES);
  });
});

it('받지 못하면 다시 펼쳐 보라고 알린다', async () => {
  const broken = Promise.reject(new Error('끊김'));
  broken.catch(() => undefined);
  const failures: [Record<string, unknown>, unknown][] = [
    [{}, broken], [{ safeJsonFetch: undefined }, null], [{ escapeHtml: undefined }, FILES], [{ __attachmentsCache: undefined }, FILES],
  ];
  for (const [page, answer] of failures) {
    const told = await same({ html: detail(7), page }, async ({ call, reply }) => {
      void call('patchOrderDetailAttachments', 7, 3, 1);
      await reply(0, answer);
    });
    expect(JSON.stringify(told)).toContain('첨부를 불러오지 못했습니다');
  }
  await same({ html: '<div id="order-detail-content-7"></div>', page: { safeJsonFetch: undefined } }, async ({ call, reply }) => {
    void call('patchOrderDetailAttachments', 7, 3, 1);
    await reply(0, null);
  });
});

it('받는 사이 다시 열었으면 늦게 온 답을 버린다', async () => {
  const late = Promise.reject(new Error('끊김'));
  late.catch(() => undefined);
  for (const answer of [FILES, late]) {
    const told = await same({ html: detail(7) }, async ({ call, reply, shot }) => {
      void call('patchOrderDetailAttachments', 7, 3, 1);
      Reflect.set(window, '__orderDetailLoadGen', { 7: 2 });
      void call('patchOrderDetailAttachments', 7, 3, 2);
      await reply(0, answer);
      shot('늦은 답 뒤');
      await reply(1, [PHOTO]);
    });
    expect(JSON.stringify(told)).toContain('>1개<');
  }
});

it('받는 사이 다른 화면에 갔다 와도 새 화면을 건드리지 않는다', async () => {
  await same({ html: detail(7) }, async ({ call, reply, shot, swap }) => {
    void call('patchOrderDetailAttachments', 7, 3, 1);
    swap('<p>다른 화면</p>');
    swap(detail(7));
    await reply(0, FILES);
    shot('늦은 답 뒤');
    // 다시 실린 옛 화면 스크립트는 받아 둔 것을 새 그릇으로 바꿔 건다.
    for (const [name, value] of Object.entries({ __orderDetailLoadGen: { 7: 5 }, __attachmentsCache: {}, __attachmentsCacheAt: {}, __orderDetailImageGroups: {}, __drawingGatewayImageGroups: {} })) {
      Reflect.set(window, name, value);
    }
    void call('patchOrderDetailAttachments', 7, 3, 5);
    await reply(1, FILES);
    shot('새 그릇에 채운 뒤');
    // 글을 바꿔 주는 함수도 처음 것을 붙들지 않고 그때그때 창에서 찾는다. 사라졌으면 둘 다 그리다 멈춘다.
    Reflect.deleteProperty(window, 'escapeHtml');
    void call('patchOrderDetailAttachments', 7, 3, 5);
    await reply(2, FILES);
  });
});

it('화면을 여러 번 옮겨도 한 번 누르면 한 번만 열린다', async () => {
  const told = await same({ html: detail(7) }, async ({ call, reply, swap }) => {
    for (let turn = 0; turn < 3; turn += 1) swap(detail(7));
    void call('patchOrderDetailAttachments', 7, 3, 1);
    await reply(0, FILES);
    document.querySelector<HTMLElement>('.erp-attach-thumb')?.click();
  });
  expect(told.filter((one) => Array.isArray(one) && one[0] === '크게 엶')).toHaveLength(1);
});

it('누르는 일이 이미 걸려 있으면 또 걸지 않는다', async () => {
  const told = await same({ html: '<div id="one"></div>', page: { __FOMS_MAIN_ATTACH_STRIP_BOUND: true } }, ({ call }) => {
    const box = document.getElementById('one');
    if (box) box.innerHTML = String(call('buildMainAttachThumbsHtml', 7, [PHOTO]));
    pressAll();
  });
  expect(told.filter((one) => Array.isArray(one) && one[0] === '하나만 엶')).toHaveLength(0);
});

it('옛 스크립트가 걸던 이름을 하나도 빼지 않는다', async () => {
  const [names] = await same({}, () => undefined);
  expect(names).toEqual(['걸린 이름', [
    '__FOMS_MAIN_ATTACH_STRIP_BOUND', 'buildDwAttachPanelHtml', 'buildMainAttachThumbsHtml', 'buildOrderRoleAssigneesHtml', 'erpNormalizeConstructionWorkerNames',
    'invalidateOrderDetailRuntimeState', 'orderDetailIsImageFile', 'parseAttachmentsPayload', 'patchOrderDetailAttachments', 'registerOrderDetailDrawingViewerGroups',
    'resetOrderDetailContainerState', 'resolveOrderRoleAssignees', 'sanitizeAttachmentUrl',
  ]]);
});
