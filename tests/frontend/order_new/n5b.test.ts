// @vitest-environment happy-dom
/** 첨부, 칸 거들기, 같은 고객 안내가 옛 스크립트와 똑같이 움직이는지 본다. */
import { describe, expect, it, vi } from 'vitest';
import { card, same, type Ui } from './n5b-run';

type Api = Record<string, (...args: unknown[]) => unknown>;
type Plan = 'ok' | 'bare' | 'no' | 'broken' | 'down';
const api = () => Reflect.get(window, 'FomsWizardAttachments') as Api;
const el = (selector: string) => document.querySelector<HTMLElement>(selector)!;
const nth = (i: number) => document.querySelectorAll('.card')[i]!;

function server(log: unknown[], plans: Plan[]) {
  let n = 0;
  vi.stubGlobal('fetch', vi.fn((url: string, init: RequestInit) => {
    const form = init.body as FormData;
    log.push(['fetch', url, init.method, init.credentials, [...form.entries()].map(([k, v]) => [k, typeof v === 'string' ? v : v.name])]);
    const plan = plans[n] ?? 'ok';
    n += 1;
    if (plan === 'down') return Promise.reject(new Error('down'));
    const data = { tmp_key: `k${n}`, filename: n === 2 ? 'b.MP4' : `f${n}.jpg`, ...(plan === 'bare' ? {} : { view_url: `/v/${n}` }) };
    return Promise.resolve({ json: () => (plan === 'broken' ? Promise.reject(new Error('x')) : Promise.resolve({ success: plan !== 'no', data })) });
  }));
}

function choose(i: number, names: string[]) {
  const input = nth(i).querySelector('input')!;
  Object.defineProperty(input, 'files', { value: names.map((name) => new File(['x'], name)), configurable: true });
  input.dispatchEvent(new Event('change'));
}

const bind = (log: unknown[]) => api().bindAll!(el('#foms-wizard-root'), 'd-1', () => { log.push(['save']); });
const read = (log: unknown[]) => { log.push(['read', api().readAttachments!(nth(0)), api().readAttachments!(nth(1)), api().readAttachments!(null)]); };
const bootstrapStub = (log: unknown[]) => Reflect.set(window, 'bootstrap', { Modal: { getOrCreateInstance: (m: HTMLElement) => ({ hide: () => log.push(['hide', m.id]) }) } });

async function upload(ui: Ui, plans: Plan[], names: string[]) {
  server(ui.log, plans);
  bind(ui.log);
  choose(1, names);
  await ui.wait();
  read(ui.log);
  ui.shot('올린 뒤');
}

describe('첨부', () => {
  it('여러 개 올리다 몇 개가 실패해도 나머지를 올린다', async () => {
    const log = await same('attachments', () => {}, async (ui) => {
      // 고른 파일 칸은 다 올린 뒤에 비운다.
      Object.defineProperty(nth(1).querySelector('input')!, 'value', { configurable: true, get: () => '', set: (v: string) => ui.log.push(['cleared', v]) });
      await upload(ui, ['ok', 'no', 'broken', 'down', 'bare'], ['a.jpg', 'b.jpg', 'c.jpg', 'd.jpg', 'e.jpg']);
      choose(0, []);
      bind(ui.log);
      api().bindCard!(null, 'd-1');
    });
    expect(log.filter((e) => (e as unknown[])[0] === 'fetch')).toHaveLength(5);
  });

  it('줄인 사진을 올리고, 줄이지 못하면 원래 파일을 올린다', async () => {
    await same('attachments', () => {}, async (ui) => {
      let n = 0;
      Reflect.set(window, 'compressImageFile', (file: File, options: unknown) => {
        ui.log.push(['compress', file.name, options]);
        n += 1;
        return n === 1 ? Promise.resolve(new File(['y'], 'small.jpg')) : Promise.reject(new Error('x'));
      });
      Reflect.set(window, 'FOMSPhotoCapture', { initPhotoCapture: (r: Element) => ui.log.push(['capture', r.id]) });
      await upload(ui, [], ['a.png', 'b.png']);
    });
  });

  it('올리는 중에 카드가 지워져도 그대로 끝낸다', async () => {
    await same('attachments', () => {}, async (ui) => {
      server(ui.log, []);
      bind(ui.log);
      const gone = nth(0);
      choose(0, ['a.jpg', 'b.jpg']);
      gone.remove();
      await ui.wait();
      ui.log.push(['gone', gone.innerHTML, api().readAttachments!(gone)]);
    });
  });

  it('큰 창에서 지우면 목록에서 빠지고 저장한다', async () => {
    for (const shared of [true, false]) {
      await same('attachments', () => {}, async (ui) => {
        bootstrapStub(ui.log);
        if (shared) Reflect.set(window, 'fomsOpenErpAttachmentPreviewModal', (r: unknown) => ui.log.push(['modal', r]));
        ui.click('#erp-attachment-preview-delete');
        await upload(ui, ['ok', 'ok', 'bare'], ['a.jpg', 'b.mp4', 'c.jpg']);
        for (const i of [0, 1, 2]) nth(1).querySelectorAll<HTMLElement>('[data-attachment-index]')[i]!.click();
        const thumb = nth(1).querySelectorAll<HTMLElement>('[data-attachment-index]')[1]!;
        thumb.click();
        ui.click('#erp-attachment-preview-delete');
        ui.click('#erp-attachment-preview-delete');
        read(ui.log);
      });
    }
  });

  it('큰 창을 띄울 수 없으면 새 탭에서 연다', async () => {
    await same('attachments', () => {}, async (ui) => {
      await upload(ui, ['ok', 'bare'], ['a.jpg', 'b.jpg']);
      const thumbs = () => nth(1).querySelectorAll<HTMLElement>('[data-attachment-index]');
      thumbs()[0]!.click();
      thumbs()[1]!.click();
      thumbs()[0]!.setAttribute('data-attachment-index', '9');
      thumbs()[0]!.click();
      thumbs()[0]!.setAttribute('data-attachment-index', 'x');
      thumbs()[0]!.click();
      nth(1).querySelector<HTMLElement>('[data-wizard-attachment-preview]')!.click();
      el('#erpAttachmentPreviewModal').remove();
      bootstrapStub(ui.log);
      thumbs()[1]!.setAttribute('data-attachment-index', '0');
      thumbs()[1]!.click();
    });
  });

  it('저장해 둔 첨부를 넣고 비운다', async () => {
    await same('attachments', () => {}, async (ui) => {
      api().applyAttachments!(nth(0), [null, {}, { tmp_key: 'a b/1' }, { tmp_key: 'z', filename: 'z.jpg', view_url: '/z' }]);
      api().applyAttachments!(null, []);
      read(ui.log);
      ui.shot('넣은 뒤');
      api().applyAttachments!(nth(1), 'x');
      api().resetCard!(nth(0));
      api().resetCard!(null);
      api().renderPreview!(document.createElement('div'));
      api().bindAll!(null, 'd-1');
      read(ui.log);
    });
  });

  it('화면을 갈아 끼우면 새 화면에도 묶이고 앞 화면의 미리보기는 잊는다', async () => {
    await same('attachments', () => {}, async (ui) => {
      bootstrapStub(ui.log);
      await upload(ui, ['ok'], ['a.jpg']);
      nth(1).querySelector<HTMLElement>('[data-attachment-index]')!.click();
      await ui.again();
      bind(ui.log);
      ui.click('#erp-attachment-preview-delete');
      el('#cards').insertAdjacentHTML('beforeend', card(3));
      await upload(ui, [], ['n.jpg']);
    });
  });
});

describe('칸 거들기', () => {
  it('주소 찾기와 도움말', async () => {
    await same('enrich', () => {}, async (ui) => {
      ui.click('[data-wizard-postcode]');
      ui.shot('주소 도구 없음');
      let answer: object = {};
      el('#wiz-address').addEventListener('input', () => ui.log.push(['typed']));
      Reflect.set(window, 'daum', { Postcode: class {
        constructor(private options: { oncomplete: (d: object) => void }) {}
        open() { this.options.oncomplete(answer); }
      } });
      for (const next of [{}, { address: '셋' }, { jibunAddress: '둘', address: '셋' }, { roadAddress: '하나', jibunAddress: '둘' }]) {
        answer = next;
        el('#wiz-address').blur();
        ui.click('[data-wizard-postcode]');
        ui.shot('주소');
      }
      ui.click('[data-wizard-help]');
      Reflect.set(window, 'fomsShowToast', (text: string) => ui.log.push(['toast', text]));
      ui.click('[data-wizard-help]');
    });
  });

  it('연락처를 고를 수 있는 기기에서만 단추를 보인다', async () => {
    const picked: unknown[] = [];
    let list: unknown = [{ name: ['홍길동'], tel: ['010-0000-0000'] }];
    const setup = () => {
      picked.length = 0;
      Object.defineProperty(navigator, 'contacts', { configurable: true, value: {
        select: (...args: unknown[]) => {
          picked.push(args);
          return list === 'no' ? Promise.reject(new Error('x')) : Promise.resolve(list);
        },
      } });
    };
    for (const given of [list, [{ name: [], tel: [] }], [{}], [], 'no']) {
      list = given;
      await same('enrich', setup, async (ui) => {
        ui.click('[data-wizard-contacts]');
        await ui.wait();
        ui.shot('처음');
        ui.log.push(['select', picked.splice(0)]);
        list = [{ name: ['김철수'], tel: ['010-1111-1111'] }];
        ui.click('[data-wizard-contacts]');
        await ui.wait();
        list = given;
      });
    }
  });

  it('고르는 칸, 직접 적기, 불러온 값, 늘어나는 칸', async () => {
    await same('enrich', () => {}, async (ui) => {
      const heard = ['wiz-time', 'wiz-color'];
      for (const id of heard) el(`#${id}`).addEventListener('input', () => ui.log.push(['stored', id, el(`#${id}`) && (el(`#${id}`) as HTMLInputElement).value]));
      ui.shot('처음');
      for (const value of ['09:00', '__custom__', '', '17:00']) {
        ui.type('[data-combo-for="wiz-time"]', value, 'change');
        ui.type('#wiz-time-custom', `직접 ${value}`);
        ui.shot(value);
      }
      for (const value of ['흰색', ' 흰색 ', '__custom__', '초록', '']) {
        ui.type('#wiz-color', value, 'change');
        ui.shot(value);
      }
      el('#memo').style.height = '';
      ui.type('#memo', '한 줄\n두 줄');
      ui.type('#wiz-phone', '1');
      ui.shot('적은 뒤');
      el('#cards').insertAdjacentHTML('beforeend', '<textarea class="foms-wizard__autosize" id="late"></textarea>');
      await ui.wait();
      ui.shot('새 칸');
      await ui.again();
      ui.type('[data-combo-for="wiz-time"]', '08:30', 'change');
    });
  });
});
