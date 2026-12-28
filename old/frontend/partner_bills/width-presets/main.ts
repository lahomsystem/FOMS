/** 협력사마다 빼는 폭 단추를 불러오고 저장한다. */
import { part } from '../lib/dom';
import { call } from '../lib/request';
import { startOnce } from '../lib/start';
import { addRow, collect, hideEmpty, showEmpty, type Preset } from './rows';

type Saved = { version: number; presets?: Preset[]; product_names?: string[] };

function start(root: HTMLElement): void {
  if (!root.querySelector('[data-pwp-rows]')) return; // 협력사가 하나도 없으면 안내 글만 있다
  new PresetPage(root).load();
}

class PresetPage {
  private readonly org: HTMLSelectElement;
  private readonly body: HTMLElement;
  private readonly add: HTMLButtonElement;
  private readonly save: HTMLButtonElement;
  private version = 0;
  private products: string[] = [];
  /** 마지막으로 다 읽은 협력사. 저장은 이 협력사로만 보낸다. */
  private loadedOrg: string | null = null;
  /** 화면이 가리키는 협력사(불러오는 중에도). */
  private shownOrg: string;
  /** 저장 안 한 줄이 있을 때 넘어가려고 한 번 고른 협력사. */
  private pendingOrg: string | null = null;
  /** 불러온 차례. 늦게 온 답을 버린다. */
  private seq = 0;
  private dirty = false;

  constructor(private readonly root: HTMLElement) {
    this.org = part(root, '[data-pwp-org]');
    this.body = part(root, '[data-pwp-rows]');
    this.add = part(root, '[data-pwp-add]');
    this.save = part(root, '[data-pwp-save]');
    this.shownOrg = this.org.value;
    this.add.addEventListener('click', () => {
      hideEmpty(this.body);
      this.addRow({});
      this.dirty = true;
    });
    this.body.addEventListener('input', () => { this.dirty = true; });
    this.body.addEventListener('change', () => { this.dirty = true; });
    this.save.addEventListener('click', () => this.send());
    this.org.addEventListener('change', () => this.changeOrg());
  }

  async load(): Promise<void> {
    const mine = ++this.seq;
    const org = this.org.value;
    this.loadedOrg = null;
    this.lock(true);
    this.body.textContent = '';
    this.dirty = false; // 비우면서 생기는 change 는 고친 것이 아니다
    this.status('불러오는 중…');
    const res = await call<Saved>(this.url(org));
    if (mine !== this.seq) return;
    if (!res.ok) {
      this.status(res.error + ' 협력사를 다시 고르면 다시 불러옵니다.');
      return;
    }
    this.loadedOrg = org;
    this.draw(res.data);
    this.lock(false);
    this.status('');
  }

  private async send(): Promise<void> {
    if (!this.loadedOrg) return;
    const mine = this.seq;
    this.lock(true);
    this.status('저장하는 중…');
    const res = await call<Saved>(this.url(this.loadedOrg), { presets: collect(this.body), version: this.version });
    if (mine !== this.seq) return; // 저장하는 사이 협력사를 바꿨으면 새로 불러오는 쪽이 화면을 맡는다
    this.lock(false);
    if (!res.ok) {
      this.status(res.error);
      return;
    }
    this.draw(res.data);
    this.status('✓ 저장했습니다.');
  }

  /** 저장 안 한 줄이 있으면 한 번 말리고, 같은 협력사를 다시 고르면 넘어간다. */
  private changeOrg(): void {
    const next = this.org.value;
    if (this.dirty && this.pendingOrg !== next) {
      this.pendingOrg = next;
      this.org.value = this.shownOrg;
      this.status('저장 안 한 줄이 있습니다. 저장하거나, 넘어가려면 같은 협력사를 다시 골라 주세요.');
      return;
    }
    this.pendingOrg = null;
    this.dirty = false;
    this.shownOrg = next;
    history.replaceState(null, '', this.root.dataset.page + '?org=' + encodeURIComponent(next));
    this.load();
  }

  private draw(data: Saved): void {
    this.version = data.version;
    this.dirty = false;
    this.products = data.product_names || [];
    this.body.textContent = '';
    (data.presets || []).forEach((preset) => this.addRow(preset));
    if (!this.body.children.length) showEmpty(this.body);
  }

  private addRow(preset: Preset): void { addRow(this.body, preset, this.products, () => { this.dirty = true; }); }

  private lock(on: boolean): void {
    this.save.disabled = on;
    this.add.disabled = on;
  }

  private url(org: string): string { return this.root.dataset.api + '/' + org; }

  private status(text: string): void { part(this.root, '[data-pwp-status]').textContent = text; }
}

startOnce('[data-pwp-root]', start);
