/** 그림 파일로 내려받고 폴더에 넣는 일이 옛것과 같은지 본다. */
import { expect, test, vi } from 'vitest';
import { exact } from './mixed-values';
import type { Page } from './old-wizard';
import { done, look, sameSaving, settle, sheets, type SaveHands } from './save-kit';

const TWO = (): ReturnType<typeof sheets> => sheets({ form: { page_no: '7' } }, { form: { page_no: '-' } }, { form: { page_no: ' 12 ' } });

/** 브라우저가 폴더 하나를 준 것처럼 한다. 만든 폴더와 파일을 적는다. */
function folder(diary: string[], { name = '도면', permission, broken = '' }: { name?: string; permission?: () => unknown; broken?: string } = {}): object {
  const fail = (step: string): void => { if (broken.startsWith(step)) throw Object.assign(new Error(`${step} 실패`), { name: broken.split(' ')[1] ?? 'Error' }); };
  const writable = (file: string): object => ({
    write: (blob: Blob) => { fail('write'); diary.push(`씀 ${file} ${blob.type} ${blob.size}`); },
    close: () => { fail('close'); diary.push(`닫음 ${file}`); return Promise.resolve(); },
  });
  const dir = (path: string): object => ({
    getFileHandle: (file: string, options: object) => { diary.push(`파일 ${path}/${file} ${exact(options)}`); return Promise.resolve({ createWritable: () => { fail(`create${file}`); return Promise.resolve(writable(file)); } }); },
  });
  return {
    name, getFileHandle: () => undefined,
    getDirectoryHandle: async (path: string, options: object) => { diary.push(`폴더 ${name}/${path} ${exact(options)}`); await Promise.resolve(); fail('dir'); return dir(path); },
    ...(permission ? { requestPermission: (options: object) => { diary.push(`권한 ${exact(options)}`); return permission(); } } : {}),
  };
}

/** 저장소 하나를 흉내 낸다. `broken` 이면 그 일이 실패한다. */
function storage(diary: string[], kept: unknown, broken = ''): void {
  type Request = { result?: unknown; error?: Error; onsuccess?(): void; onerror?(): void; onupgradeneeded?(): void };
  let value = kept, exists = false;
  const later = (step: string, result: unknown, before: (one: Request) => void = () => undefined): Request => {
    const request: Request = { result };
    void Promise.resolve().then(() => {
      before(request);
      if (broken !== step) { request.onsuccess?.(); return; }
      request.error = new Error(`${step} 실패`);
      request.onerror?.();
    });
    return request;
  };
  const store = {
    get: (key: string) => later('get', (diary.push(`꺼냄 ${key}`), value)),
    put: (one: { name: string }, key: string) => { value = one; diary.push(`넣음 ${key} ${one.name}`); return later('put', key); },
    delete: (key: string) => { value = undefined; diary.push(`지움 ${key}`); return later('delete', undefined); },
  };
  const db = {
    objectStoreNames: { contains: () => exists },
    createObjectStore: (name: string) => { exists = true; diary.push(`만듦 ${name}`); },
    close: () => { diary.push('저장소 닫음'); },
    transaction: (name: string, mode: string) => {
      const work: { objectStore(): typeof store; oncomplete?(): void } = { objectStore: () => store };
      diary.push(`일 ${name} ${mode}`);
      void Promise.resolve().then(() => Promise.resolve()).then(() => { work.oncomplete?.(); });
      return work;
    },
  };
  vi.stubGlobal('indexedDB', broken === 'none' ? undefined : { open: (name: string, version: number) => { diary.push(`엶 ${name} ${version}`); return later('open', db, (request) => { request.onupgradeneeded?.(); }); } });
}

/** 폴더 고르는 창. `answer` 가 없으면 그 기능이 없는 브라우저다. */
function picker(diary: string[], answer?: () => unknown): void {
  vi.stubGlobal('showDirectoryPicker', answer && (async (options: object) => { diary.push(`고르기 ${exact(options)}`); await Promise.resolve(); return answer(); }));
}

const named = (name: string, message = '막힘'): Error => Object.assign(new Error(message), { name });
const stop = (error: unknown) => (): never => { throw error; };

test('PNG 하나를 내려받는 이름과 알림이 옛것과 같다', async () => {
  const seen = await sameSaving(TWO(), async (hands) => {
    const looks = [];
    for (const at of [0, 1, 2]) {
      hands.call('switchSheet', at);
      looks.push(await done(hands, 'exportPng'));
    }
    vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((give) => { give(null); });
    looks.push(await done(hands, 'exportPng'));
    for (const error of [new Error('찍지 못함'), new Error(''), null]) {
      Reflect.set(window, 'html2canvas', () => Promise.reject(error as Error));
      looks.push(await done(hands, 'exportPng'));
    }
    vi.advanceTimersByTime(2000);
    looks.push([look(hands)]);
    hands.state.sheets = [];
    return [...looks, await done(hands, 'exportPng'), await done(hands, 'exportAll')];
  });
  const names = seen.slice(0, 3).map((one) => /내려받기[\\",]+(.*?\.png)/.exec(String(one))?.[1]);
  expect(names).toEqual(['CLAUDE-TEST-손님7.png', 'CLAUDE-TEST-손님2.png', 'CLAUDE-TEST-손님12.png']);
});

test('시트마다 찍기 바로 앞에 화면에 알려, 앞 시트의 칸 머리가 찍히지 않는다', async () => {
  const [turns] = await sameSaving(TWO(), async (hands) => {
    const seen: string[] = [], shoot = Reflect.get(window, 'html2canvas') as (...given: unknown[]) => unknown;
    hands.get<Record<string, (() => void)[]>>('coreHandlers').export = [() => { seen.push('알림'); }];
    Reflect.set(window, 'html2canvas', (...given: unknown[]) => { seen.push('찍음'); return shoot(...given); });
    await done(hands, 'exportAll');
    return [seen];
  });
  expect(turns).toBe(exact(['알림', '찍음', '알림', '찍음', '알림', '찍음']));
});

test('고객 이름과 쪽 번호가 어떻든 파일과 폴더 이름이 옛것과 같다', async () => {
  for (const name of ['가/나:다*?"<>|\n\r\t라', ' 홍길동 ', '///']) {
    const options = TWO();
    options.loaded!.customer_name = name;
    for (const now of [new Date('2026-07-08T03:00:00Z'), new Date('2026-12-31T14:59:00Z')]) {
      await sameSaving({ ...options, now }, (hands) => Promise.resolve([
        hands.call('exportFolderName'),
        ...[undefined, null, '', '-', '1', '01', '1a', ' 3 ', 5, 0].map((page_no) => hands.call('exportSheetFilename', { form: { page_no } }, 4)),
        hands.call('exportSheetFilename', null, 0), hands.call('exportSheetFilename', {}, 1),
      ]));
    }
  }
});

/** 메뉴 줄을 보고, 모두 내보내고, 폴더를 바꾸고, 다시 내보낸다. */
async function useFolders(hands: SaveHands): Promise<unknown[]> {
  hands.diary.sort();   // 화면을 띄우며 한 일은 옛 `init` 과 시험이 부르는 차례가 달라 가지런히 놓고 본다
  const looks: unknown[] = [look(hands)];
  hands.call('switchSheet', 1);
  for (const name of ['exportAll', 'exportAll', 'changeExportDir', 'exportAll']) {
    looks.push(await done(hands, name));
    await settle();
    looks.push([look(hands)]);
  }
  return looks;
}

type Setting = (page: Page, diary: string[]) => void;
const SETTINGS: Record<string, Setting> = {
  '기억한 폴더 없음': (_page, diary) => { storage(diary, undefined); picker(diary, () => folder(diary)); },
  '이름 없는 폴더': (_page, diary) => { storage(diary, undefined); picker(diary, () => folder(diary, { name: '' })); },
  '기억한 폴더 있음': (_page, diary) => { storage(diary, folder(diary, { permission: () => Promise.resolve('granted') })); picker(diary, () => folder(diary, { name: '새 폴더' })); },
  '권한을 거절함': (_page, diary) => { storage(diary, folder(diary, { permission: () => Promise.resolve('denied') })); picker(diary, () => folder(diary, { name: '새 폴더' })); },
  '권한 묻다 실패': (_page, diary) => { storage(diary, folder(diary, { permission: () => Promise.reject(new Error('안 됨')) })); picker(diary, () => null); },
  '기억한 것이 폴더가 아님': (_page, diary) => { storage(diary, { name: '글' }); picker(diary, () => folder(diary)); },
  '고르다 취소': (_page, diary) => { storage(diary, undefined); picker(diary, stop(named('AbortError'))); },
  '고르다 실패': (_page, diary) => { storage(diary, undefined); picker(diary, stop(named('SecurityError'))); },
  '까닭 없이 실패': (_page, diary) => { storage(diary, undefined); picker(diary, stop(null)); },
  '저장소가 없음': (_page, diary) => { storage(diary, undefined, 'none'); picker(diary, () => folder(diary)); },
  '저장소를 못 엶': (_page, diary) => { storage(diary, folder(diary), 'open'); picker(diary, () => folder(diary)); },
  '저장소에서 못 꺼냄': (_page, diary) => { storage(diary, folder(diary), 'get'); picker(diary, () => folder(diary)); },
  '저장소에 못 넣음': (_page, diary) => { storage(diary, undefined, 'put'); picker(diary, () => folder(diary)); },
  '폴더가 사라짐': (_page, diary) => { storage(diary, folder(diary, { broken: 'dir NotFoundError' })); picker(diary, () => folder(diary)); },
  '폴더 권한이 끊김': (_page, diary) => { storage(diary, folder(diary, { broken: 'dir NotAllowedError' }), 'delete'); picker(diary, () => folder(diary)); },
  '폴더를 못 만듦': (_page, diary) => { storage(diary, folder(diary, { broken: 'dir' })); picker(diary, () => folder(diary)); },
  '파일을 못 씀': (_page, diary) => { storage(diary, folder(diary, { broken: 'write' })); picker(diary, () => folder(diary)); },
  '파일을 못 닫음': (_page, diary) => { storage(diary, folder(diary, { broken: 'close' })); picker(diary, () => folder(diary)); },
  '폴더에 쓸 수 없는 브라우저': (_page, diary) => { storage(diary, undefined); picker(diary); },
};

test.each(Object.entries(SETTINGS))('모두 내보내기: %s', async (_name, prepare) => {
  await sameSaving(TWO(), useFolders, prepare);
});

test('폴더를 여는 사이 시트를 옮겼는데 열지 못하면 보던 시트로 돌아온다', async () => {
  await sameSaving(TWO(), async (hands) => {
    let refuse: (error: Error) => void = () => undefined;
    const folder = { name: '도면', getDirectoryHandle: () => new Promise((_resolve, reject) => { refuse = reject; }) };
    hands.call('exportAllToDirectory', folder);
    hands.call('switchSheet', 1);
    refuse(new Error('열지 못함'));
    await settle();
    return [look(hands), hands.get('current')];
  });
});

test('그림 찍는 라이브러리는 처음 한 번만 싣고, 싣지 못하면 다음에 다시 해 본다', async () => {
  const seen = await sameSaving(sheets({}), async (hands) => {
    const ready: unknown = Reflect.get(window, 'html2canvas');
    const scripts: HTMLScriptElement[] = [];
    Reflect.deleteProperty(window, 'html2canvas');
    vi.spyOn(document.head, 'appendChild').mockImplementation((node) => {
      const script = node as unknown as HTMLScriptElement;
      scripts.push(script);
      hands.diary.push(`실음 ${script.src} ${script.integrity} ${script.crossOrigin} ${script.async}`);
      return node;
    });
    const looks = [];
    const finish = async (result: 'error' | 'empty' | 'ready'): Promise<void> => {
      looks.push(await done(hands, 'exportPng'), await done(hands, 'exportPng'));
      if (result === 'ready') Reflect.set(window, 'html2canvas', ready);
      const script = scripts[scripts.length - 1]!;
      if (result === 'error') script.onerror?.(new Event('error')); else script.onload?.(new Event('load'));
      await settle();
      looks.push([look(hands)]);
    };
    await finish('error');
    await finish('empty');
    await finish('ready');
    looks.push(await done(hands, 'exportPng'), scripts.length);
    return looks;
  });
  expect(seen[seen.length - 1]).toBe('3');
});
