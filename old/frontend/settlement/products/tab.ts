/** 제품별 탭을 켠다. 탭이 처음 열릴 때 받아 오고, 공통 기간이 바뀌면 다시 받는다. */

import { OFFLINE } from '../lib/api';
import { closestTo, find, setHidden, setText } from '../lib/dom';
import { stopWhenRemoved, watchAttribute } from '../lib/watch';
import { applyClick, initialView } from './controls';
import type { Frame } from './frame';
import { buildModel } from './model';
import type { Model } from './model';
import { renderAll } from './render';
import { getProducts, productsUrl } from './request';
import { createTip } from './tooltip';
import type { Tip } from './tooltip';
import { renderTrend } from './trend';
import { watchWidth } from './watch';

const TAB_ATTRIBUTE = 'data-settlement-active-tab';
const RANGE_ATTRIBUTE = 'data-settlement-date-range';

/** 탭의 네 가지 모습. 불러오는 중 · 실패 · 권한 없음 · 내용이다. */
type State = 'loading' | 'error' | 'denied' | 'ready';

class ProductsTab {
  private readonly tip: Tip;
  private readonly view = initialView();
  private model: Model | null = null;
  private lastRequest = 0;
  private loaded = false;

  constructor(private readonly root: HTMLElement, private readonly shell: HTMLElement) {
    this.tip = createTip(find(root, '[data-products-tt]'));
  }

  start(): void {
    this.root.addEventListener('click', this.clicked);
    // 요약 탭만 보고 나가면 제품별 집계는 부르지 않는다.
    if (this.isOpen()) this.ensureLoaded();
    stopWhenRemoved(this.root, [
      watchAttribute(this.shell, TAB_ATTRIBUTE, this.tabWritten),
      // 아직 안 연 탭은 열 때 새 기간으로 받는다.
      watchAttribute(this.shell, RANGE_ATTRIBUTE, () => {
        if (this.loaded) void this.load();
      }),
      watchWidth(find(this.root, '[data-products-trend]'), this.redrawTrend),
    ]);
  }

  private isOpen(): boolean {
    return this.shell.getAttribute(TAB_ATTRIBUTE) === 'products';
  }

  private ensureLoaded(): void {
    if (this.loaded) return;
    this.loaded = true;
    void this.load();
  }

  private async load(): Promise<void> {
    this.lastRequest += 1;
    const request = this.lastRequest;
    this.show('loading');
    const reply = await getProducts(productsUrl(this.root, this.shell));
    if (request !== this.lastRequest) return; // 늦게 온 답이 새 기간 화면을 덮지 않게 버린다.
    if (!reply.ok) {
      this.show(reply.status === 403 ? 'denied' : 'error', reply.message);
      return;
    }
    try {
      this.model = buildModel(reply.data);
      this.show('ready');
      this.redraw();
    } catch {
      this.show('error', OFFLINE);
    }
  }

  private show(state: State, detail = ''): void {
    setHidden(find(this.root, '[data-products-loading]'), state !== 'loading');
    setHidden(find(this.root, '[data-products-error]'), state !== 'error');
    setHidden(find(this.root, '[data-products-denied]'), state !== 'denied');
    setHidden(find(this.root, '[data-products-grid]'), state !== 'ready');
    if (state === 'error' && detail) setText(find(this.root, '[data-products-error-detail]'), detail);
    if (state !== 'ready') this.tip.hide();
  }

  private frame(): Frame | null {
    return this.model ? { root: this.root, model: this.model, view: this.view, tip: this.tip } : null;
  }

  private redraw(): void {
    const frame = this.frame();
    if (frame) renderAll(frame);
  }

  private readonly redrawTrend = (): void => {
    const frame = this.frame();
    if (frame && this.root.isConnected) renderTrend(frame);
  };

  private readonly tabWritten = (): void => {
    if (!this.isOpen()) {
      this.tip.hide();
      return;
    }
    this.ensureLoaded();
    this.redraw(); // 숨어 있을 때 그린 추이 차트를 보이는 폭으로 다시 그린다.
  };

  private readonly clicked = (event: Event): void => {
    if (closestTo(event, '[data-products-retry]')) {
      void this.load();
      return;
    }
    if (applyClick(event, this.root, this.view)) this.redraw();
  };
}

export function setUpProducts(shell: HTMLElement): void {
  const root = find(shell, '[data-foms-settlement-products]');
  if (root) new ProductsTab(root, shell).start();
}
