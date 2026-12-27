/** 자재 관리 · 통계 화면을 옛 스크립트와 새 스크립트로 한 번씩 열어, 보낸 요청과 화면을 모아 준다. 이름은 모두 지어낸 것이다. */
import { expect, vi } from 'vitest';
import type { FreeName, Material } from '../../../frontend/production_materials/admin/types';
import oldAdmin from '../../../static/js/production/foms-production-materials-admin.js?raw';
import oldApi from '../../../static/js/production/foms-production-materials-admin-api.js?raw';
import oldView from '../../../static/js/production/foms-production-materials-admin-view.js?raw';
import oldStats from '../../../static/js/production/foms-production-materials-stats.js?raw';
import language from '../../../static/js/production/foms-production-lang.js?raw';
import adminTemplate from '../../../templates/production_materials/materials.html?raw';
import statsTemplate from '../../../templates/production_materials/materials_stats.html?raw';
import { need, plainHtml, settled } from '../support/screen';

export const API = '/api/production/materials';

/** 서버로 나간 그대로. 헤더와 본문은 차례까지 견주려고 글로 둔다. */
export interface Call {
  method: string;
  url: string;
  credentials: string | undefined;
  headers: string;
  body: string | null;
}

type Answer = (call: Call) => Response | Promise<Response>;

export const json = (body: unknown, status = 200): Answer => () => new Response(JSON.stringify(body), { status });
export const good = (data: unknown): Answer => json({ success: true, data, error: null });
export const refusal = (status: number, code: string, error: string | null): Answer => json({ success: false, data: { code }, error }, status);
/** 점검 화면처럼 JSON 이 아닌 답. */
export const notJson: Answer = () => new Response('<!doctype html><title>점검 중</title>', { status: 502 });
export const offline: Answer = () => Promise.reject(new TypeError('Failed to fetch'));

export function material(values: Partial<Material> = {}): Material {
  return {
    id: 1, name: '18T 시험판', category: 'BOARD', unit: '장', models: ['시험 A-01', '시험 A-02'], pinned: true, active: true,
    sort_order: 10, updated_at: '2026-12-15T16:30:00', updated_by_name: '시험직원가', ...values,
  };
}

/** 고를 목록에 없는 종류와 단위, 고친 적 없는 줄, 꺼 둔 줄까지 하나씩 있다. */
export const materials = (): Material[] => [
  material(),
  material({ id: 2, name: '시험 엣지', category: 'EDGE', unit: 'm', models: [], pinned: false, sort_order: 20, updated_at: null, updated_by_name: null }),
  material({ id: 3, name: '<b>15T</b> 시험판', models: ['시험 B-01'], pinned: false, sort_order: 30, updated_at: '2026-12-15T09:00:00+09:00' }),
  material({ id: 4, name: '시험 옛것', category: 'OLD', unit: '통', sort_order: 40, updated_at: '모르는 때' }),
  material({ id: 5, name: '시험 경첩', category: 'HARDWARE', unit: '개', models: [], active: false, sort_order: 5, updated_at: '2026-01-02T03:04:05Z' }),
  material({ id: 6, name: '시험 거울', category: 'GLASS', unit: '장', models: [], active: false, sort_order: 6 }),
];

export const freeNames = (): FreeName[] => [
  { name: '시험 실리콘', unit: '개', count: 3, last_at: '2026-12-20T15:00:00', last_by_name: '시험직원나' },
  { name: '시험 본드', unit: '통', count: 1, last_at: null, last_by_name: null },
];

/** 한 번 연 화면. 단계마다 화면을 적어 둔다. */
export class Visit {
  /** 마지막으로 적은 화면. */
  get last(): string { return this.shots[this.shots.length - 1] ?? ''; }

  readonly calls: Call[] = [];
  readonly shots: string[] = [];
  /** 답을 정해 두지 않은 요청. 두 화면이 나란히 '연결 끊김'이 되어 같아 보이는 일을 막는다. */
  readonly unanswered: string[] = [];
  private readonly answers = new Map<string, Answer>();

  constructor(private readonly begin: () => unknown) {}

  async open(): Promise<void> {
    await this.begin();
    await this.shot();
  }

  /** "PATCH /주소" 의 답을 정한다. 주소에는 물음표 뒤를 적지 않는다. */
  on(route: string, answer: Answer): void {
    this.answers.set(route, answer);
  }

  readonly fetch = (url: string, init: RequestInit = {}): Promise<Response> => {
    const call: Call = {
      method: init.method ?? 'GET', url, credentials: init.credentials,
      headers: JSON.stringify(init.headers), body: (init.body as string | undefined) ?? null,
    };
    this.calls.push(call);
    this.look(); // 요청을 보내는 순간의 화면. 새 파일은 늦게 실려 '연 바로 뒤'로는 견줄 수 없다.
    const answer = this.answers.get(`${call.method} ${url.split('?')[0]}`);
    if (answer) return Promise.resolve(answer(call));
    this.unanswered.push(`${call.method} ${url}`);
    return Promise.reject(new Error('답을 정하지 않은 요청'));
  };

  /** 밀린 일이 끝난 뒤의 화면을 적는다. 칸에 적힌 값은 HTML 에 드러나지 않아 따로 적는다. */
  async shot(): Promise<void> {
    await settled();
    this.look();
  }

  look(): void {
    const page = document.body.cloneNode(true) as HTMLElement;
    for (const root of page.querySelectorAll('[data-fpm-admin], [data-fms-page]')) {
      // 두 번 묶이지 않게 해 두는 표지는 옛것과 새것이 서로 다르다.
      root.removeAttribute('data-fpm-bound');
      root.removeAttribute('data-started');
    }
    const values = [...document.querySelectorAll<HTMLInputElement>('input, select')].map((node) => `${node.value}/${node.checked}`);
    this.shots.push(`${page.innerHTML}\n${values.join('|')}`);
  }

  async press(selector: string, index = 0): Promise<void> {
    this.all<HTMLElement>(selector)[index]!.click();
    await this.shot();
  }

  async change(selector: string, value: string, index = 0): Promise<void> {
    const node = this.all<HTMLInputElement>(selector)[index]!;
    node.value = value;
    node.dispatchEvent(new Event('change', { bubbles: true }));
    await this.shot();
  }

  async check(selector: string, index = 0): Promise<void> {
    const node = this.all<HTMLInputElement>(selector)[index]!;
    node.checked = !node.checked;
    node.dispatchEvent(new Event('change', { bubbles: true }));
    await this.shot();
  }

  async key(selector: string, value: string, init: KeyboardEventInit = { key: 'Enter' }): Promise<boolean> {
    const node = need<HTMLInputElement>(document, selector);
    node.value = value;
    const event = new KeyboardEvent('keydown', { bubbles: true, cancelable: true, ...init });
    node.dispatchEvent(event);
    await this.shot();
    return event.defaultPrevented;
  }

  private all<T extends Element>(selector: string): T[] {
    const found = [...document.querySelectorAll<T>(selector)];
    if (!found.length) throw new Error(`화면에 ${selector} 자리가 없습니다.`);
    return found;
  }
}

const run = (script: string): void => { new Function(script)(); };
const GLOBALS = ['FomsMatAdminApi', 'FomsMatAdminView', 'FomsProdLang', 'fomsHub', 'fomsCsrfToken'];

function clear(): void {
  document.body.innerHTML = '';
  for (const name of GLOBALS) Reflect.deleteProperty(window, name);
}

interface Screen {
  html: string;
  attributes: Record<string, string>;
  /** 화면 스크립트보다 먼저 있는 것. */
  before(): void;
  old: string[];
  fresh(): Promise<unknown>;
}

type Story = (visit: Visit) => Promise<void>;

async function visitWith(screen: Screen, begin: () => unknown, story: Story): Promise<Visit> {
  clear();
  document.body.innerHTML = screen.html;
  const root = need(document, '[data-fpm-admin], [data-fms-page]');
  for (const [name, value] of Object.entries(screen.attributes)) root.setAttribute(name, value);
  const visit = new Visit(begin);
  vi.stubGlobal('fetch', visit.fetch);
  screen.before();
  try {
    await story(visit);
  } finally {
    vi.unstubAllGlobals();
    clear();
  }
  if (visit.unanswered.length) throw new Error(`답을 정하지 않은 요청입니다: ${visit.unanswered.join(', ')}`);
  return visit;
}

/** 같은 일을 옛 화면과 새 화면에서 한 번씩 하고, 둘이 같은지 본 뒤 새 화면의 것을 준다. */
async function compare(screen: Screen, story: Story): Promise<Visit> {
  const old = await visitWith(screen, () => screen.old.forEach(run), story);
  vi.resetModules();
  const fresh = await visitWith(screen, screen.fresh, story);
  expect(fresh.calls).toEqual(old.calls);
  expect(fresh.shots).toEqual(old.shots);
  return fresh;
}

const CATEGORIES = '["BOARD","EDGE","GLASS","HARDWARE","ETC"]';
const NEW_FORM = /<div class="fpm-panel">\s*<h3>새 자재 넣기[\s\S]*?<\/button>\s*<\/div>\s*<\/div>/;

/** 관리 화면. `readOnly` 면 고칠 수 없는 사람이 보는 화면이다. */
export function admin(story: Story, { readOnly = false, token = true, attributes = {} as Record<string, string> } = {}): Promise<Visit> {
  const html = plainHtml(adminTemplate);
  return compare({
    html: readOnly ? html.replace(NEW_FORM, '') : html,
    attributes: { 'data-can-edit': String(!readOnly), 'data-fpm-cats': CATEGORIES, 'data-fpm-units': '["장","m","개"]', 'data-fpm-api': API, ...attributes },
    before: () => { if (token) Object.assign(window, { fomsCsrfToken: () => '시험표시' }); },
    old: [oldApi, oldView, oldAdmin],
    fresh: () => import('../../../frontend/production_materials/admin/main'),
  }, async (visit) => {
    visit.on(`GET ${API}`, good({ materials: materials() }));
    visit.on(`GET ${API}/free-names`, good({ names: freeNames() }));
    await story(visit);
  });
}

export const PRESETS = {
  week: { from: '2026-12-21', to: '2026-12-27' }, month: { from: '2026-12-01', to: '2026-12-31', month: 12 },
  last: { from: '2026-11-01', to: '2026-11-30', month: 11 }, today: '2026-12-24',
};

/** 통계 화면. `words` 를 주면 그 표로 영어 화면을 연다. `script` 를 끄면 글을 바꾸는 스크립트가 없는 화면이다. */
export function stats(story: Story, { words = null as object | null, script = true, attributes = {} as Record<string, string> } = {}): Promise<Visit> {
  const english: Record<string, string> = words ? { 'data-foms-prod-words': JSON.stringify(words) } : {};
  return compare({
    html: plainHtml(statsTemplate),
    attributes: { 'data-fms-api': `${API}/stats`, 'data-fms-presets': JSON.stringify(PRESETS), ...english, ...attributes },
    before: () => { if (script) run(language); },
    old: [oldStats],
    fresh: () => import('../../../frontend/production_materials/stats/main'),
  }, story);
}
