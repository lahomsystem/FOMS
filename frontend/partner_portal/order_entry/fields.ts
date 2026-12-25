/** 제품명 · 연락처 · 날짜 · 시간 칸의 입력을 돕는다. */
import { ask } from '../../shell/hub';
import { openProductPicker } from '../items/product-picker';
import type { ProductTree } from '../items/product-picker-list';
import { bindAddress } from './address';

interface Choice { value: string; text: string }
interface NameGroups { groups: { label: string; items?: string[] }[]; tree?: ProductTree; length?: undefined }
type Names = (string[] & { groups?: undefined }) | NameGroups;

interface SpecPicker {
  openSingle(options: {
    title: string; anchor: Element | null; current: string;
    topItems: Choice[]; groups: { label: string; items: Choice[] }[]; onPick: (value: string) => void;
  }): void;
}

interface Calendar {
  currentYear: number; currentMonth: number;
  redraw(): void; open(): void; formatDate(date: Date, format: string): string;
}
type CalendarHook = (dates: Date[], text: string, fp: Calendar) => void;
interface CountHooks {
  onReady: CalendarHook; onOpen: CalendarHook; onMonthChange: CalendarHook; onYearChange: CalendarHook;
  onDayCreate: (dates: Date[], text: string, fp: Calendar, el: HTMLElement & { dateObj: Date }) => void;
}
interface Flatpickr { (input: HTMLInputElement, options: object): Calendar; l10ns?: { ko?: object } }
interface DayCount { count?: number; amount?: string }

function readNames(): Names {
  const el = document.querySelector('[data-pp-product-names]');
  if (!el) return [];
  try {
    const list = JSON.parse(el.getAttribute('data-pp-product-names') || '[]');
    if (list && Array.isArray(list.groups)) return list;
    return Array.isArray(list) ? list.filter(function (n: unknown) { return typeof n === 'string' && n; }) : [];
  } catch (_) {
    return [];
  }
}

function asItems(names: string[]): Choice[] { return names.map(function (n) { return { value: n, text: n }; }); }

function bindProductPick(names: Names): void {
  const items = Array.isArray(names) ? asItems(names) : [];
  const groups = Array.isArray(names) ? [] : names.groups.map(function (g) { return { label: g.label, items: asItems(g.items || []) }; });
  document.addEventListener('click', function (ev) {
    const btn = (ev.target as Element).closest('[data-pp-product-pick]');
    if (!btn) return;
    ev.preventDefault();
    const wrap = btn.closest('.erp-calc-field');
    const input = wrap && wrap.querySelector<HTMLInputElement>('[data-k="product_name"]');
    if (!input) return;
    const onPick = function (value: string) {
      input.value = value;
      // 왼쪽 제품 목록이 이 이벤트를 듣고 이름을 다시 그린다.
      input.dispatchEvent(new Event('input', { bubbles: true }));
    };
    if (!Array.isArray(names) && Array.isArray(names.tree) && names.tree.length) {
      openProductPicker({ tree: names.tree, current: input.value, onPick: onPick });
      return;
    }
    const picker = ask<SpecPicker>('ErpSpecPicker');
    if (!picker) return;
    picker.openSingle({
      title: '제품 선택',
      anchor: wrap,
      current: input.value,
      topItems: items,
      groups: groups,
      onPick: onPick
    });
  });
}

/** 우리 formatPhoneAuto 와 같은 규칙: 10자리 02 번호 2-4-4, 11자리 3-4-4, 10자리 3-3-4, 그 밖은 그대로. */
function formatPhone(value: string): string {
  const d = String(value || '').replace(/[^0-9]/g, '');
  if (d.length === 10 && d.startsWith('02')) return '02-' + d.slice(2, 6) + '-' + d.slice(6);
  if (d.length === 11) return d.slice(0, 3) + '-' + d.slice(3, 7) + '-' + d.slice(7);
  if (d.length === 10) return d.slice(0, 3) + '-' + d.slice(3, 6) + '-' + d.slice(6);
  return value || '';
}

function bindPhone(input: HTMLInputElement): void {
  const manual = document.getElementById(input.id + 'Manual') as HTMLInputElement | null;
  function apply(): void {
    if (manual && manual.checked) return;
    input.value = formatPhone(input.value);
  }
  // 번호 뒤에 메모를 적어 둔 연락처는 "수동입력"을 켜 둔다. 안 켜면 칸을 지나가기만 해도 메모가 지워진다.
  if (manual && /[^0-9\s()+.-]/.test(input.value)) manual.checked = true;
  ['input', 'blur', 'change'].forEach(function (type) { input.addEventListener(type, apply); });
  if (manual) manual.addEventListener('change', apply);
}

/** 희망 시공일 달력: 칸마다 그날 저희 전체 시공 건수 · 내 회사 출고가(/api/partner/construction-calendar). */
function countsOptions(url: string): CountHooks {
  const days: Record<string, DayCount> = {};
  const loaded: Record<string, boolean> = {};
  function load(fp: Calendar): void {
    const month = fp.currentYear + '-' + String(fp.currentMonth + 1).padStart(2, '0');
    if (loaded[month]) return;
    loaded[month] = true;
    fetch(url + '?month=' + month, { credentials: 'same-origin' })
      .then(function (resp) { return resp.json(); })
      .then(function (data) {
        if (!data || !data.success) return;
        Object.assign(days, data.data.days || {});
        fp.redraw();
      })
      .catch(function () { loaded[month] = false; });
  }
  return {
    onReady: function (_d, _s, fp) { load(fp); },
    onOpen: function (_d, _s, fp) { load(fp); },
    onMonthChange: function (_d, _s, fp) { load(fp); },
    onYearChange: function (_d, _s, fp) { load(fp); },
    onDayCreate: function (_d, _s, fp, el) {
      const info = days[fp.formatDate(el.dateObj, 'Y-m-d')];
      if (!info || (!info.count && !info.amount)) return;
      const tag = document.createElement('span');
      tag.className = 'pp-fp-count';
      tag.textContent = (info.count ? info.count + '건' : '') + (info.amount ? ' ' + info.amount : '');
      el.appendChild(tag);
    }
  };
}

function bindDate(input: HTMLInputElement): void {
  const flatpickr = ask<Flatpickr>('flatpickr');
  if (typeof flatpickr !== 'function') return;
  const locale = flatpickr.l10ns && flatpickr.l10ns.ko ? 'ko' : 'default';
  const options = { dateFormat: 'Y-m-d', allowInput: true, disableMobile: true, locale: locale };
  const countsUrl = input.getAttribute('data-pp-date-counts');
  if (countsUrl) Object.assign(options, countsOptions(countsUrl));
  const picker = flatpickr(input, options);
  const opener = document.querySelector('[data-pp-date-open="' + input.id + '"]');
  if (opener) opener.addEventListener('click', function () { picker.open(); });
}

/** 시간 고르기: 오전 · 오후 · 종일은 글자 칸(이름이 붙은 칸)에 그대로, "직접 입력"이면 글자 칸을 보인다. */
function bindTime(select: HTMLSelectElement): void {
  const input = document.getElementById(select.getAttribute('data-pp-time-select')!) as HTMLInputElement | null;
  if (!input) return;
  select.addEventListener('change', function () {
    const direct = select.value === '__direct__';
    input.classList.toggle('d-none', !direct);
    input.value = direct ? '' : select.value;
    if (direct) input.focus();
  });
}

/** 화면마다 한 번 부른다. 화면에 없는 칸은 건너뛴다. */
export function bindFields(): void {
  const names = readNames();
  if (names.length || (names.groups && names.groups.length)) bindProductPick(names);
  const modal = document.querySelector<HTMLElement>('[data-pp-address]');
  if (modal) bindAddress(modal);
  Array.prototype.forEach.call(document.querySelectorAll('[data-pp-phone]'), bindPhone);
  Array.prototype.forEach.call(document.querySelectorAll('[data-pp-date]'), bindDate);
  Array.prototype.forEach.call(document.querySelectorAll('[data-pp-time-select]'), bindTime);
}
