/** 휴무 신청 창. 달력에서 쉴 날을 골라 신청한다. */
import { html, setHtml } from '../../shell/html';
import { calendarCells, MANY_DAYS, sumLine, sumOf } from './calendar';
import { cancelDayoff } from './cancel';
import type { DayoffBook, DayoffInfo } from './data';
import { requestOn, sendRequest } from './data';
import { monthNumber, monthOf, phoneToday } from '../days';
import { closeLayers, layerBody, openLayer, showProblem, showToast } from './layers';

/** 이번 달부터 이만큼 뒤 달까지 넘겨 볼 수 있다. */
const MONTHS_AHEAD = 6;

const FRAME = html`<div class="fdo-dim" data-fdo-close></div>
  <div class="fdo-sheet" role="dialog" aria-modal="true" aria-label="휴무 신청">
    <div class="fdo-grab"></div>
    <p class="fdo-sh-t"><span>🌙 휴무 신청</span><button type="button" class="fdo-pill" data-fdo-mine>내 휴무 ›</button></p>
    <div class="fdo-rules">*최소 7일전에 휴무신청을 해주셔야 합니다.<br>*월 4회 이상 휴무시에는 물량 배정에 불리하실수 있습니다.</div>
    <div data-fdo-main><div class="fdo-empty">불러오는 중입니다.</div></div>
  </div>`;

const FORM = html`<div class="fdo-mhead"><button type="button" data-fdo-mon="-1" aria-label="지난달">‹</button>
    <span data-fdo-mtitle></span><button type="button" data-fdo-mon="1" aria-label="다음 달">›</button>
  </div>
  <div class="fdo-cal" data-fdo-cal></div>
  <div class="fdo-legend"><span><i class="fdo-sw-lock"></i>7일 안이라 못 고름</span><span><i class="fdo-sw-done"></i>받은 휴무</span>
    <span><i class="fdo-sw-wait"></i>기다림</span><span class="fdo-lg-work">· 시공 잡힘</span>
  </div>
  <div class="fdo-sum" data-fdo-sum></div>
  <div class="fdo-warn" data-fdo-warn hidden>이번 달 휴무가 4번이 됩니다. 물량 배정에 불리하실 수 있습니다.</div>
  <input class="fdo-memo" type="text" maxlength="200" data-fdo-memo placeholder="하실 말씀(안 적어도 됩니다)" aria-label="하실 말씀">
  <div class="fdo-spacer"></div>
  <button type="button" class="fdo-btn" data-fdo-go>휴무 신청하기</button>`;

/** 이미 받은 휴무이거나 신청해 둔 칸. */
const TAKEN = ['is-done', 'is-wait'];

export class RequestSheet {
  private picks: string[] = [];
  /** 보고 있는 달. 처음 그리기 전에는 null 이다. */
  private month: number | null = null;
  private firstMonth = 0;
  private lastMonth = 0;

  constructor(private readonly book: DayoffBook, private readonly openMine: () => void) {}

  async open(): Promise<void> {
    this.picks = [];
    this.month = null;
    openLayer('sheet', FRAME);
    await this.book.load();
    this.draw();
  }

  press(target: Element): void {
    if (!target.closest('[data-fdo-layer="sheet"]')) return;
    const day = target.closest<HTMLButtonElement>('[data-fdo-d]');
    const arrow = target.closest('[data-fdo-mon]');
    const submit = target.closest<HTMLButtonElement>('[data-fdo-go]');
    if (day) this.pressDay(day);
    else if (arrow) this.turnMonth(Number(arrow.getAttribute('data-fdo-mon')));
    else if (submit) void this.submit(submit);
    else if (target.closest('[data-fdo-mine]')) this.openMine();
    else if (target.closest('[data-fdo-close]')) closeLayers();
  }

  private draw(): void {
    const body = layerBody('sheet');
    if (!body) return;
    const { info, problem } = this.book;
    if (!info) {
      showProblem(body, problem);
      return;
    }
    const today = info.today || phoneToday();
    this.firstMonth = monthNumber(today);
    this.lastMonth = this.firstMonth + MONTHS_AHEAD;
    // 이번 달에 고를 수 있는 날이 없으면 고를 수 있는 첫 달부터 보여 준다.
    this.month ??= Math.min(Math.max(this.firstMonth, monthNumber(info.min_date || today)), this.lastMonth);
    setHtml(body, FORM);
    this.paint();
  }

  private paint(): void {
    const body = layerBody('sheet');
    const { info } = this.book;
    if (body?.querySelector('[data-fdo-cal]') && info && this.month !== null) this.paintMonth(body, info, this.month);
  }

  private paintMonth(body: HTMLElement, info: DayoffInfo, shown: number): void {
    const { year, month } = monthOf(shown);
    const sum = sumOf(shown, info, this.picks);
    const part = <T extends HTMLElement>(mark: string): T => body.querySelector<T>(`[${mark}]`)!;
    setHtml(part('data-fdo-cal'), calendarCells(shown, info, this.picks));
    part('data-fdo-mtitle').textContent = `${year}년 ${month}월`;
    part<HTMLButtonElement>('data-fdo-mon="-1"').disabled = shown <= this.firstMonth;
    part<HTMLButtonElement>('data-fdo-mon="1"').disabled = shown >= this.lastMonth;
    setHtml(part('data-fdo-sum'), sumLine(this.picks, sum, info));
    part('data-fdo-warn').hidden = sum.total < MANY_DAYS;
  }

  private pressDay(cell: HTMLButtonElement): void {
    const day = cell.getAttribute('data-fdo-d') ?? '';
    if (TAKEN.some((name) => cell.classList.contains(name))) void this.cancel(cell, day);
    else if (!cell.classList.contains('is-lock')) this.toggle(day);
  }

  /** 고르던 날과 적던 말씀이 지워지지 않게 달력만 다시 그린다. */
  private async cancel(cell: HTMLButtonElement, day: string): Promise<void> {
    const { info } = this.book;
    if (!info) return;
    const request = requestOn(day, info);
    if (!request) {
      if (day >= (info.today ?? '')) showToast('출고 담당이 넣은 휴무입니다. 바꾸시려면 출고 담당에게 말씀해 주세요.', 4000);
      return;
    }
    if (!await cancelDayoff(this.book, request, cell)) return;
    if (this.book.info) this.paint();
    else this.draw();
  }

  private toggle(day: string): void {
    this.picks = this.picks.includes(day) ? this.picks.filter((pick) => pick !== day) : [...this.picks, day].sort();
    this.paint();
  }

  private turnMonth(step: number): void {
    const next = (this.month ?? 0) + step;
    if (next < this.firstMonth || next > this.lastMonth) return;
    this.month = next;
    this.paint();
  }

  private async submit(button: HTMLButtonElement): Promise<void> {
    if (button.disabled) return;
    if (!this.picks.length) {
      showToast('쉴 날짜를 달력에서 먼저 골라 주세요.', 3000);
      return;
    }
    const memo = layerBody('sheet')?.querySelector<HTMLInputElement>('[data-fdo-memo]')?.value.trim() ?? '';
    button.disabled = true;
    const problem = await sendRequest(this.picks, memo);
    if (problem) {
      button.disabled = false;
      showToast(problem, 4000);
      return;
    }
    this.picks = [];
    showToast('휴무를 신청했습니다. 출고 담당이 받아 주면 달력에 뜹니다.');
    await this.book.load();
    this.draw();
  }
}
