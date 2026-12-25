/**
 * 승인 대기 AI 업무 제안 한 칸의 상태 — 읽기 · 다시 그리기 · 옆 창 열고 닫기 · 알림.
 *
 * 읽기 GET /api/erp-actions/inbox 한 번 → PC 카드(셋까지 + 'n개 더 보기') · 왼쪽 AI 직원 수 · 폰 카드.
 * [자세히] · 폰 카드 제목 → GET /proposals/<번호> → 옆 창. 볼 수 없는 제안 주소는 빨간 오류 대신 쉬운 글.
 */

import { getJson, setStatus } from '../shell/dom';
import { build } from './erp-aside';
import { todayText } from './erp-card';
import { awake, later, render, renderPc, type ErpParts, type ErpState } from './erp-list';
import type { ErpCtx, ErpDetail, ErpHost, ErpList } from './erp-types';

const GONE = '이 제안을 열 수 없습니다. 이미 처리됐거나 내가 맡은 업무가 아닙니다.';

export interface ScreenState extends ErpState {
  /** 주소 ?proposal=<번호> — 있으면 처음부터 연다. */
  start: string;
  detail: ErpDetail | null;
  shownAt: number;
  busy: boolean;
}

function fromQuery(name: string, pattern: RegExp): string {
  const m = new RegExp('[?&]' + name + '=([^&]*)').exec(window.location.search || '');
  const value = m ? decodeURIComponent(m[1]!) : '';
  return pattern.test(value) ? value : '';
}

function partsOf(section: Element): ErpParts {
  const q = function (sel: string) { return section.querySelector<HTMLElement>(sel)!; };
  return { status: q('[data-erp-status]'), cards: q('[data-erp-cards]'), count: q('[data-erp-count]'),
           moreRow: q('[data-erp-more-row]'), rest: q('[data-erp-rest]'), moreText: q('[data-erp-more-text]') };
}

export class ErpScreen {
  readonly api: string;
  readonly parts: ErpParts;
  readonly state: ScreenState = { data: null, expanded: false, agent: fromQuery('agent', /^(cs|schedule|ops)$/),
                                  start: fromQuery('proposal', /^\d+$/), detail: null, shownAt: 0, busy: false };

  constructor(section: Element, readonly host: ErpHost) {
    this.api = section.getAttribute('data-erp-api') || '/api/erp-actions';
    this.parts = partsOf(section);
  }

  readonly ctx = (): ErpCtx => ({ rejectCodes: (this.state.data && this.state.data.reject_codes) || [], today: todayText(),
                                  phone: this.host.isPhone(), selected: this.state.detail ? this.state.detail.id : null });

  /** 알림 — PC 는 이 칸의 알림 줄, 폰은 승인 대기 알림 줄(이 칸은 폰에서 숨는다). */
  say(text: string, kind?: string): void {
    const target = this.host.isPhone() ? document.querySelector('[data-ds-inbox-status]') : this.parts.status;
    setStatus(target || this.parts.status, text, kind);
  }

  render(): void {
    render(this.state, this.parts, this.host, this.ctx);
  }

  renderPc(): void {
    renderPc(this.state, this.parts, awake(this.state, later()), this.ctx);
  }

  async load(): Promise<boolean> {
    const res = await getJson<ErpList>(this.api + '/inbox');
    if (!res.ok) { this.say(res.error, 'error'); return false; }
    this.state.data = res.data;
    this.render();
    return true;
  }

  showDetail(detail: ErpDetail, message?: string, kind?: string): HTMLElement {
    this.state.detail = detail;
    this.state.shownAt = window.performance.now();
    const node = build(detail, this.ctx());
    this.host.openAside(node);
    if (message) setStatus(node.querySelector('[data-erp-card-status]'), message, kind);
    this.renderPc();
    return node;
  }

  async openDetail(id: number | string, message?: string): Promise<ErpDetail | null> {
    const res = await getJson<ErpDetail>(this.api + '/proposals/' + encodeURIComponent(id));
    if (!res.ok) { this.say(res.status === 404 ? GONE : res.error, res.status === 404 ? '' : 'error'); return null; }
    const node = this.showDetail(res.data, message);
    const focus = node.querySelector<HTMLElement>('[data-erp-act="close"]');
    if (focus && !message) focus.focus();
    return res.data;
  }

  closeAside(): void {
    this.state.detail = null;
    this.host.closeAside();
    this.renderPc();
  }

  viewMs(): number | null {
    return this.state.shownAt ? Math.round(window.performance.now() - this.state.shownAt) : null;
  }
}
