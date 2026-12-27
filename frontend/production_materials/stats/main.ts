/** 생산 자재 통계 화면의 시작 파일. 기간이나 공장을 고르면 다시 받아 그린다. */
import { getData } from '../../shell/api';
import { startScreen } from '../../shell/start';
import { byId, safeJsonParse } from '../lib/dom';
import { T } from '../lib/words';
import { drawCover, drawKpis } from './cards';
import { drawFamilies, drawModels, drawOver } from './tables';
import type { Days, Presets, Stats } from './types';
import { periodName } from './words';

const input = (id: string): HTMLInputElement => byId<HTMLInputElement>(id);

function draw(d: Stats): void {
  const name = periodName(d.period);
  drawCover(d);
  drawKpis(d);
  drawFamilies(d, name);
  drawOver(d);
  drawModels(d, name);
}

class StatsScreen {
  private readonly api: string;
  private readonly presets: Presets;
  private period = 'month';
  private factory = '0';
  private from = '';
  private to = '';
  /** 마지막으로 부른 차례. 늦게 온 앞의 답이 화면을 덮지 않게 한다. */
  private seq = 0;

  constructor(private readonly root: HTMLElement) {
    this.api = root.getAttribute('data-fms-api') || '/api/production/materials/stats';
    this.presets = safeJsonParse<Presets>(root.getAttribute('data-fms-presets'), {}) || {};
  }

  private days(): Required<Days> {
    if (this.period === 'custom') return { from: this.from, to: this.to };
    const p = this.presets[this.period as 'week' | 'month' | 'last'] || {};
    return { from: p.from || '', to: p.to || '' };
  }

  async load(): Promise<void> {
    const { from, to } = this.days();
    if (!from || !to || to < from) return;
    const mine = ++this.seq;
    const url = this.api + '?from=' + encodeURIComponent(from) + '&to=' + encodeURIComponent(to) + '&factory=' + this.factory;
    try {
      const data = await getData<Stats>(url, () => '');
      if (mine === this.seq) draw(data);
    } catch {
      if (mine === this.seq) byId('fmsCover').textContent = T('불러오지 못했어요. 다시 눌러 주세요.');
    }
  }

  private mark(attribute: string, value: string): void {
    for (const b of this.root.querySelectorAll(`[${attribute}]`)) b.classList.toggle('on', b.getAttribute(attribute) === value);
  }

  private pickPeriod(period: string): void {
    this.period = period;
    this.mark('data-fms-period', period);
    byId('fmsDays').hidden = period !== 'custom';
    if (period !== 'custom' || this.from) return;
    const month = this.presets.month || {};
    this.from = month.from || '';
    this.to = this.presets.today || month.to || '';
    input('fmsFrom').value = this.from;
    input('fmsTo').value = this.to;
  }

  private pickFactory(factory: string): void {
    this.factory = factory;
    this.mark('data-fms-factory', factory);
  }

  onClick(target: Element): void {
    const b = target.closest('[data-fms-period], [data-fms-factory]');
    if (!b) return;
    const factory = b.getAttribute('data-fms-factory');
    if (factory === null) this.pickPeriod(b.getAttribute('data-fms-period') || '');
    else this.pickFactory(factory);
    void this.load();
  }

  onChange(target: Element): void {
    if (target.id !== 'fmsFrom' && target.id !== 'fmsTo') return;
    this.from = input('fmsFrom').value;
    this.to = input('fmsTo').value;
    void this.load();
  }
}

function start(root: HTMLElement): void {
  const screen = new StatsScreen(root);
  root.addEventListener('click', (event) => screen.onClick(event.target as Element));
  root.addEventListener('change', (event) => screen.onChange(event.target as Element));
  void screen.load();
}

// 옛 통계 스크립트는 window 에 이름을 남기지 않고 제 화면 뿌리에만 묶이므로 걷어 낼 옛 이름이 없다.
startScreen('[data-fms-page]', '', start);
