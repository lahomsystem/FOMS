/** 첨부 목록 · 첨부 칸 · 품목 첨부가 옛 스크립트와 똑같이 도는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Attachment } from '../../../frontend/order_edit/shared/attachments';
import { nextTurn } from '../support/turn';
import { alerts, asked, clean, loadOld, reset } from './old-shared';

const load = {
  list: () => import('../../../frontend/order_edit/shared/attachments'),
  rights: () => import('../../../frontend/order_edit/shared/attachment-rights'),
  tile: () => import('../../../frontend/order_edit/shared/attachment-tile'),
  draw: () => import('../../../frontend/order_edit/shared/attachment-list'),
  item: () => import('../../../frontend/order_edit/shared/item-attachments'),
};
type From<K extends keyof typeof load> = Awaited<ReturnType<(typeof load)[K]>>;
type Api = Omit<From<'list'>, 'erpAttachments' | 'asRounds'> & From<'rights'> & From<'tile'> & From<'draw'> & From<'item'>;
type Step = (api: Api, shot: () => void) => unknown;

/** 옛 스크립트에서 이름으로 찾을 수 없는 것. */
const NOT_IN_OLD = ['erpAttachments', 'asRounds'];
const NOW = new Date(2026, 2, 5, 9, 20);

async function loadNew(): Promise<Api> {
  vi.resetModules();
  return {
    ...await load.list(), ...await load.rights(), ...await load.tile(), ...await load.draw(), ...await load.item(),
  };
}

/** 주문 번호는 불러올 때 읽으므로 먼저 건다. */
function open(orderId: number): void {
  clean();
  Reflect.set(window, 'ORDER_ID', orderId);
  Reflect.set(window, 'ERP_ORDER_ENABLED', orderId >= 0);
}

function look() {
  const cells = [...document.querySelectorAll<HTMLInputElement>('input, select')];
  return {
    html: document.body.innerHTML,
    cells: cells.map((cell) => [cell.id, cell.value, cell.disabled]),
    rights: Reflect.get(window, '__erpAttachmentPermissions'),
    asked: [...asked],
    alerts: [...alerts],
  };
}

async function run(html: string, step: Step, api: Api) {
  document.body.innerHTML = html;
  asked.length = 0;
  alerts.length = 0;
  Reflect.deleteProperty(window, '__erpAttachmentPermissions');
  vi.spyOn(console, 'error').mockImplementation((...words) => { asked.push(['오류', ...words.map(String)]); });
  // 그림 주소는 부를 때마다 달라지므로 이름으로 정한다. '이름만' 은 그림을 못 만드는 파일이다.
  vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => {
    const { name } = file as File;
    if (name === '이름만') throw new Error('못 읽음');
    return `blob:${name.length}`;
  });
  vi.useFakeTimers({ now: NOW, toFake: ['Date'] });
  const shots: unknown[] = [];
  const shot = () => { shots.push(look()); };
  let result: unknown;
  try {
    result = await step(api, shot);
  } catch (error) {
    result = `터짐: ${error instanceof Error ? error.name : String(error)}`;
  }
  await nextTurn();
  shot();
  vi.useRealTimers();
  reset();
  return { result, shots };
}

/** 같은 화면에서 옛것과 새것을 차례로 돌려 견주고 새것의 결과를 준다. */
async function same(html: string, step: Step, orderId = 7) {
  open(orderId);
  const names = Object.keys(await loadNew()).filter((name) => !NOT_IN_OLD.includes(name));
  open(orderId);
  const old = loadOld(names);
  // 옛 스크립트가 제 window 에 적는 첨부 권한을 화면의 window 에서 읽게 한다.
  Object.defineProperty(old.page, '__erpAttachmentPermissions', {
    get: () => Reflect.get(window, '__erpAttachmentPermissions'),
    set: (value) => Reflect.set(window, '__erpAttachmentPermissions', value),
  });
  const before = await run(html, step, Object.assign({} as Api, old.api));
  open(orderId);
  const after = await run(html, step, await loadNew());
  expect(after).toEqual(before);
  return { ...after, text: JSON.stringify(after) };
}

/** 새 코드는 HTML 조각을 묶음으로 주고 옛 스크립트는 글로 준다. 글끼리 견준다. */
const plain = (made: unknown): unknown => (made && typeof made === 'object' && 'text' in made ? made.text : made);

const el = <T extends HTMLElement = HTMLElement>(selector: string): T => {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`${selector} 이 없다`);
  return found;
};

const row = (name: string) => `<div class="erp-item-row"><input data-erp="product_name" value="${name}"><input type="file" class="pick"><div class="erp-item-attachments-gallery"><div class="text-muted">연결된 실측 이미지가 없습니다.</div></div></div>`;
const parts = (rows: string[], removable: string) => `
  <input type="file" id="erp-attachments-input"><div id="erp-attachments-status"></div>
  <div id="erp-attachments-progress" class="d-none"><div id="erp-attachments-progress-bar"></div></div>
  <button data-bs-target="#erp-mobile-collapse-attachments-body" aria-expanded="false"><i class="fa-chevron-right"></i></button>
  <div class="collapse" id="erp-mobile-collapse-attachments-body"></div>
  <div id="erp-attachments-gallery" data-can-remove-drawing-file="${removable}"></div>
  <div id="erp-items">${rows.map(row).join('')}</div>
  <div id="erpAttachmentPreviewModal"><select id="erp-attachment-preview-item-select"></select><button id="erp-attachment-preview-unlink"></button><button id="erp-attachment-preview-delete"></button></div>`;
const pc = (rows = ['붙박이장', ''], removable = '1') => `<div>${parts(rows, removable)}</div>`;
const phone = (rows?: string[], removable?: string) => `<div class="erp-order-mobile-form">${pc(rows, removable)}</div>`;
const BOTH = [['PC', pc], ['폰', phone]] as const;

const FILES: Attachment[] = [
  { id: 1, category: 'measurement', filename: '실측 <1>.jpg', file_type: 'image', small_url: '/s1', thumbnail_view_url: '/t1', view_url: '/v1', download_url: '/d1', item_index: 0 },
  { id: 2, category: 'measurement', filename: '실측2.jpg', file_type: 'image', thumbnail_view_url: '/t2', view_url: '/v2', item_index: 1 },
  { id: 3, category: 'measurement', filename: '현장.mp4', file_type: 'video', view_url: '/v3', item_index: 0 },
  { id: 4, category: ' DRAWING ', filename: '옛 도면.png', file_type: 'image', view_url: '/v4', is_superseded: true, storage_key: 'k4', drawing_final_rank: 1, drawing_final_total: 2 },
  { id: 5, category: 'drawing', filename: '최종2.png', file_type: 'image', view_url: '/v5', storage_key: 'k"5', drawing_final_rank: 2, drawing_final_total: 2, can_delete: true },
  { id: 6, category: 'drawing', filename: '최종1.png', file_type: 'image', thumbnail_view_url: '/t6', view_url: '/v6', storage_key: 'k6', drawing_final_rank: 1, drawing_final_total: 2 },
  { id: 7, category: 'drawing', filename: '직접.pdf', file_type: 'file', storage_key: 'k7', drawing_final_total: 2, item_index: '1' },
  { id: 8, category: 'construction', filename: '시공.mp4', file_type: 'video', thumbnail_view_url: '/t8', view_url: '/v8' },
  { id: 9, category: 'as', filename: 'AS.jpg', file_type: 'image', view_url: '/v9', as_kind: 'drawing' },
  { id: 10, category: 'as', filename: 'AS2.jpg', file_type: 'image', view_url: '/v10', as_kind: 'photo' },
  { id: 11, category: 'production', filename: '생산.png', file_type: 'image', view_url: '/v11', production_old: true, production_label: '지난 도면 <2>' },
  { id: 12, category: '모름', filename: null, file_type: null, item_index: -1 },
  { id: 13, category: 'measurement', filename: '빈 그림', file_type: 'image' },
  { id: 14, category: 'construction', filename: '빈 영상', file_type: 'video' },
];

/** 서버 답을 차례대로 준다. 하나만 남으면 그것을 계속 준다. */
function server(...answers: unknown[]): void {
  const left = [...answers];
  vi.stubGlobal('fetch', vi.fn(async (url: string, options?: RequestInit) => {
    asked.push([url, options]);
    const next = left.length > 1 ? left.shift() : left[0];
    if (next instanceof Error) throw next;
    return new Response(JSON.stringify(next));
  }));
}
const list = (attachments: Attachment[] | null, more = {}) => ({ success: true, attachments, ...more });

const rounds = (count: number) => vi.stubGlobal('erpAsRounds', {
  set: (value: unknown) => { asked.push(['회차', value]); },
  count: () => count,
  sectionHtml: (label: string, photos: Attachment[]) => `<p>${label} 회차 ${photos.map((a) => a.id).join()}</p>`,
});

afterEach(reset);

describe('첨부 목록', () => {
  it.each(BOTH)('%s 에서 받은 첨부를 분류마다 보여 준다', async (_, page) => {
    for (const removable of ['1', '']) {
      const { text } = await same(page(undefined, removable), (api) => {
        server(list(FILES));
        api.erpApplyAttachmentPermissionsFromBootstrap({ attachment_permissions: { is_admin: true } });
        return api.erpLoadAttachments();
      });
      expect(text).toContain('최종');
      expect(text).toContain('지난 도면');
      expect(text.includes('data-dw-remove-one')).toBe(removable === '1');
    }
  });

  it.each(BOTH)('%s 에서 분류 하나만 있거나 아무것도 없을 때도 같다', async (_, page) => {
    for (const files of [null, [], ...FILES.map((one) => [one])]) {
      await same(page(), (api) => {
        server(list(files));
        return api.erpLoadAttachments();
      });
    }
  });

  it.each(BOTH)('%s 에서 지난 AS 회차가 있으면 AS 자리에 그 화면을 넣는다', async (_, page) => {
    for (const count of [0, 2]) {
      for (const files of [[], FILES]) {
        const { text } = await same(page(), (api) => {
          rounds(count);
          server(list(files, { as_rounds: [{ no: 1 }] }));
          return api.erpLoadAttachments();
        });
        expect(text.includes('AS 회차')).toBe(count > 0);
      }
    }
  });

  it('목록을 못 받으면 까닭을 적고, 받을 주문이 없으면 묻지 않는다', async () => {
    for (const answer of [{ success: false, message: '권한 없음' }, { success: false }, new Error('끊김')]) {
      const { text } = await same(pc(), (api) => { server(answer); return api.erpLoadAttachments(); });
      expect(text).toContain('text-danger');
    }
    for (const orderId of [0, -1]) {
      await same(pc(), (api) => { server(list(FILES)); return api.erpLoadAttachments(); }, orderId);
      expect(asked).toEqual([]);
    }
    await same('', (api) => { server(list(FILES)); return api.erpLoadAttachments(); });
  });

  it('번호로 첨부를 찾고 지금 쓰는 첨부만 센다', async () => {
    const { result } = await same(pc(), async (api) => {
      server(list(FILES));
      await api.erpLoadAttachments();
      return [api.erpGetAttachmentById('5')?.filename, api.erpGetAttachmentById(99), api.erpCountCurrentAttachments(FILES),
        ['', null, undefined, 'x', 1.5, -1, 0, '3'].map((one) => api.erpParseAttachmentItemIndex(one)),
        [FILES[0], FILES[3], FILES[8], 'drawing', 'as', null].map((one) => api.erpAttachmentSupportsItemLink(one)),
        ['1', null, 5].map((one) => plain(api.erpBuildAttachmentItemOptions(one)))];
    });
    expect(result).toEqual(expect.arrayContaining(['최종2.png', null, 13]));
  });
});

describe('품목 연결', () => {
  it('첨부를 다른 품목에 잇거나 푼다', async () => {
    for (const value of ['1', '', '0', '-3', 'x', null, undefined]) {
      await same(pc(), (api) => { server({ success: true }, list(FILES)); return api.erpLinkAttachmentToItem(2, value); });
    }
    for (const answer of [{ success: false, message: '막힘' }, { success: false }, new Error('끊김')]) {
      const { text } = await same(pc(), (api) => { server(answer); return api.erpLinkAttachmentToItem(2, '0'); });
      expect(text).toContain('text-danger');
    }
  });

  it('품목을 지우면 뒤 품목의 첨부를 하나씩 당긴다', async () => {
    for (const removed of [0, 1, 5, -1]) {
      const { text } = await same(pc(), async (api) => {
        server(list(FILES), { success: true });
        await api.erpLoadAttachments();
        await api.erpReindexItemLinkedAttachmentsAfterItemRemoval(removed);
      });
      expect(text.includes('PATCH')).toBe(removed === 0 || removed === 1);
    }
    await same(pc(), async (api) => {
      server(list(FILES), { success: false, message: '막힘' });
      await api.erpLoadAttachments();
      await api.erpReindexItemLinkedAttachmentsAfterItemRemoval(0);
    });
  });

  it('품목이 하나뿐이면 품목을 고르지 않은 실측도 보여 준다', async () => {
    const free = FILES.map((one) => ({ ...one, item_index: null }));
    for (const page of [pc, phone]) {
      for (const rows of [['하나'], ['하나', '둘']]) {
        for (const files of [free, FILES]) {
          await same(page(rows), (api) => { server(list(files)); return api.erpLoadAttachments(); });
        }
      }
    }
  });
});

describe('첨부 칸', () => {
  it('꼬리표와 이름을 옛 화면과 똑같이 만든다', async () => {
    for (const page of [pc, phone]) {
      const { text } = await same(page(), (api) => FILES.map((one) => [
        api.erpBuildAttachmentTile(one), api.erpBuildAttachmentTile(one, { showItemBadge: true }),
        api.erpSupersededBadgeHtml(one), api.erpDrawingFinalBadgeHtml(one), api.erpAsKindBadgeHtml(one),
        api.erpProductionOldName(one, '이름'),
      ].map(plain)));
      expect(text).toContain('직접 업로드');
    }
    await same(pc(), (api) => [api.erpSupersededBadgeHtml(null), api.erpDrawingFinalBadgeHtml(null),
      api.erpAsKindBadgeHtml(null), api.erpProductionOldName(null, '이름')].map(plain));
  });
});

describe('첨부 권한', () => {
  const people = [null, {}, { attachment_permissions: null }, ...[
    { is_admin: true }, { is_order_manager: true }, { current_user_id: '3' }, { current_user_id: 0 }, {},
  ].map((attachment_permissions) => ({ attachment_permissions }))];
  const owned: (Attachment | null)[] = [null, { id: 1 }, { id: 1, can_delete: true }, { id: 1, can_delete: false }, { id: 1, user_id: 3 },
    { id: 1, user_id: '3' }, { id: 1, user_id: 4 }, { id: 1, user_id: 0 }];

  it('지울 수 있는 첨부를 똑같이 가린다', async () => {
    const { result } = await same(pc(), (api) => people.map((one) => {
      api.erpApplyAttachmentPermissionsFromBootstrap(one);
      return owned.map((file) => api.erpCanDeleteAttachment(file));
    }));
    expect(new Set((result as boolean[][]).flat()).size).toBe(2);
  });

  it('크게 보는 창의 단추를 지금 첨부에 맞춘다', async () => {
    for (const file of [null, ...FILES.slice(0, 9)]) {
      await same(pc(), (api, shot) => {
        api.erpApplyAttachmentPermissionsFromBootstrap({ attachment_permissions: { is_admin: file?.id !== 2 } });
        api.erpSyncAttachmentPreviewActions(FILES[0]);
        shot();
        api.erpSyncAttachmentPreviewActions(file);
        return ['select', 'button', 'button + button'].map((one) => {
          const target = el(`#erpAttachmentPreviewModal > ${one}`);
          return [target.className, typeof target.onclick, target.onchange === null];
        });
      });
    }
    await same('', (api) => api.erpSyncAttachmentPreviewActions(FILES[0]));
  });

  it('창에서 품목을 바꾸고 풀면 단추도 따라 바뀐다', async () => {
    for (const left of [FILES, []]) {
      const { text } = await same(pc(), async (api, shot) => {
        server({ success: true }, list(left));
        api.erpSyncAttachmentPreviewActions(FILES[0]);
        const select = el<HTMLSelectElement>('#erp-attachment-preview-item-select');
        select.value = '1';
        // happy-dom 은 onchange 의 this 를 칸으로 주지 않아, 브라우저처럼 칸을 주며 부른다.
        select.onchange?.call(select, new Event('change'));
        await settle();
        shot();
        server({ success: true }, list(left));
        el('#erp-attachment-preview-unlink').click();
        await settle();
      });
      expect(text).toContain('PATCH');
    }
  });

  it('창에서 지우면 목록에서 사라진 뒤에만 창을 닫는다', async () => {
    for (const left of [[], FILES]) {
      const { text } = await same(pc(), async (api) => {
        vi.stubGlobal('confirm', () => true);
        vi.stubGlobal('bootstrap', { Modal: { getOrCreateInstance: (box: Element) => ({ hide: () => { asked.push(['닫기', box.id]); } }) } });
        server(list(FILES), { success: true }, list(left));
        await api.erpLoadAttachments();
        api.erpApplyAttachmentPermissionsFromBootstrap({ attachment_permissions: { is_admin: true } });
        api.erpSyncAttachmentPreviewActions(FILES[0]);
        el('#erp-attachment-preview-delete').click();
        await settle();
      });
      expect(text.includes('닫기')).toBe(left.length === 0);
    }
  });
});

async function settle(): Promise<void> {
  for (let turn = 0; turn < 12; turn += 1) await nextTurn();
}

const photo = (name: string, type = 'image/jpeg') => new File(['x'], name, { type });
const picked = () => [photo('거실 <1>.jpg'), photo('현장.mp4', 'video/mp4'), photo('이름만', '')];

interface Request {
  files: File[];
  onPrepareProgress: (info: object) => void;
  onUploadProgress: (info: object) => void;
  onFileDone: (info: object) => void;
}

/** 올리는 스크립트를 흉내 낸다. 도는 사이에 `between` 을 부른다. */
function uploader(between: (stage: string) => void, end: () => Promise<void> = nextTurn): void {
  vi.stubGlobal('fomsUploadOrderAttachmentsBatch', async (request: Request) => {
    const { onPrepareProgress, onUploadProgress, onFileDone, files, ...sent } = request;
    asked.push(['올리기', { ...sent, names: files.map((file) => file.name) }]);
    between('시작');
    onPrepareProgress({ done: 1, total: 3 });
    onUploadProgress({ done: 1 });
    between('도는 중');
    await end();
    const results = [{ success: true }, { success: false }, null];
    files.forEach((originalFile, i) => onFileDone({ entry: { originalFile }, result: results[i] }));
    onFileDone({ entry: { originalFile: photo('모르는 파일') }, result: { success: true } });
    between('끝');
    return { ok: 1 };
  });
}

describe('품목 첨부 올리기', () => {
  it.each(BOTH)('%s 에서 임시 칸과 진행 막대를 보여 준다', async (_, page) => {
    for (const direct of [undefined, true, false]) {
      const { text } = await same(page(), (api, shot) => {
        if (direct !== undefined) vi.stubGlobal('USE_DIRECT_UPLOAD', direct);
        server(list(FILES));
        uploader(shot);
        return api.erpUploadItemAttachments(1, picked());
      });
      for (const word of ['opt-ul-', '33%', '이미지 최적화 중', '완료', '실패', '등록 완료: 1/3']) expect(text).toContain(word);
    }
  });

  it('올릴 수 없으면 까닭을 적고 멈춘다', async () => {
    for (const [index, files] of [[-1, picked()], [1.5, picked()], [0, []], [9, picked()]] as const) {
      await same(pc(), (api, shot) => { server(list([])); uploader(shot); return api.erpUploadItemAttachments(index, [...files]); });
    }
    await same(pc(), (api, shot) => { uploader(shot); return api.erpUploadItemAttachments(0, picked()); }, -1);
    await same(pc(), (api, shot) => { server({ success: false, message: '못 만듦' }); uploader(shot); return api.erpUploadItemAttachments(0, picked()); }, 0);
    await same('', (api, shot) => { server(list([])); uploader(shot); return api.erpUploadItemAttachments(0, picked()); });
  });

  it('올리는 스크립트가 없거나 터지면 옛것처럼 막대가 남는다', async () => {
    const { result } = await same(pc(), (api) => api.erpUploadItemAttachments(0, picked()));
    expect(result).toBe('터짐: TypeError');
    await same(pc(), (api) => {
      vi.stubGlobal('fomsUploadOrderAttachmentsBatch', async () => { throw new RangeError('끊김'); });
      return api.erpUploadItemAttachments(0, picked());
    });
  });

  it('품목 줄에서 파일을 고르면 그 품목에 올리고 칸을 비운다', async () => {
    const choose = (selector: string, files: File[]) => {
      const input = el<HTMLInputElement>(selector);
      Object.defineProperty(input, 'files', { value: files, configurable: true });
      Object.defineProperty(input, 'value', { set: (value) => { asked.push(['비움', value]); }, get: () => '', configurable: true });
      return input;
    };
    const { text } = await same(pc(), async (api, shot) => {
      server(list([]));
      uploader(shot);
      await api.erpUploadItemAttachmentsPromptless(null);
      await api.erpUploadItemAttachmentsPromptless(choose('.pick', []));
      await api.erpUploadItemAttachmentsPromptless(choose('#erp-attachments-input', picked()));
      expect(asked).toEqual([]);
      await api.erpUploadItemAttachmentsPromptless(choose('.erp-item-row + .erp-item-row .pick', picked()));
    });
    expect(text).toContain('"itemIndex":1');
    expect(text).toContain('비움');
  });
});

describe('폰의 첨부 칸 펼치기', () => {
  it('첨부가 있을 때만 접힌 칸을 편다', async () => {
    const kit = () => vi.stubGlobal('bootstrap', { Collapse: { getOrCreateInstance: (box: Element, options: object) => ({ show: () => { asked.push(['펴기', box.id, options]); } }) } });
    const bare = phone().replace(/<button data-bs-target.*<\/button>/, '');
    const noIcon = phone().replace('<i class="fa-chevron-right"></i>', '');
    const opened = phone().replace('class="collapse"', 'class="collapse show"');
    for (const page of [pc(), phone(), bare, noIcon, opened, '<div class="erp-order-mobile-form"></div>']) {
      for (const set of [() => undefined, kit, () => vi.stubGlobal('bootstrap', {})]) {
        for (const files of [FILES, []]) {
          for (const count of [0, 1]) {
            await same(page, async (api) => { set(); rounds(count); server(list(files)); await api.erpLoadAttachments(); });
          }
        }
      }
    }
  });
});

describe('화면을 갈아 끼울 때', () => {
  const again = (page: string) => { document.body.innerHTML = page; };

  it('올리기가 끝나기 전에 다른 화면으로 갔다가 돌아와도 같다', async () => {
    for (const page of [pc, phone]) {
      const { text } = await same(page(), async (api, shot) => {
        let finish = () => {};
        server(list(FILES));
        uploader(shot, () => new Promise((resolve) => { finish = resolve; }));
        const upload = api.erpUploadItemAttachments(0, picked());
        await settle();
        again('<p>다른 화면</p>');
        await settle();
        again(page());
        await api.erpLoadAttachments();
        shot();
        finish();
        await upload;
      });
      expect(text).toContain('등록 완료: 1/3');
    }
  });

  it('연결 바꾸기가 끝나기 전에 다른 화면으로 갔다가 돌아와도 같다', async () => {
    const { text } = await same(pc(), async (api, shot) => {
      let finish = () => {};
      vi.stubGlobal('fetch', async (url: string, options?: RequestInit) => {
        asked.push([url, options]);
        if (options) await new Promise<void>((resolve) => { finish = resolve; });
        return new Response(JSON.stringify(list(FILES)));
      });
      await api.erpLoadAttachments();
      const link = api.erpLinkAttachmentToItem(2, '0');
      await settle();
      again('<p>다른 화면</p>');
      again(pc());
      api.erpRenderAttachments();
      shot();
      finish();
      await link;
    });
    expect(text).toContain('첨부 연결이 변경되었습니다.');
  });

  it('창이 떠 있을 때 화면이 바뀌어도 창의 단추가 눌린다', async () => {
    const { text } = await same(pc(), async (api, shot) => {
      server({ success: true }, list(FILES));
      api.erpSyncAttachmentPreviewActions(FILES[0]);
      const box = el('#erpAttachmentPreviewModal');
      document.body.appendChild(box);
      el('body > div').remove();
      shot();
      el('#erp-attachment-preview-unlink').click();
      await settle();
    });
    expect(text).toContain('PATCH');
  });
});
