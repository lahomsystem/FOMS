/**
 * 두 공장이 나눠 만드는 주문의 포장 단추를 누르면 공장마다 나눈 창을 연다. 출고 · 시공 · 생산 화면에 끼는 조각이라 문서에서 듣는다.
 * 목록 창과 창 하나를 함께 쓴다. 이 창을 쓰는 동안 붙는 is-pf 표시를 보고 CSS 가 목록 칸을 숨긴다.
 */
import { actOnFirst } from '../lib/clicks';
import type { ClickTable } from '../lib/clicks';
import { holdFocus } from '../lib/focus';
import { sheetEl } from '../list/parts';
import { arm } from './load';
import { state } from './requests';
import { leave, open, post } from './sheet';
import type { AddFields } from './sheet';

type SharedWindow = Window & {
  /** 참이면 이미 누군가 묶었다. 또 묶으면 단추가 두 번 눌린다. */
  __FOMS_PF_BOUND?: boolean;
};

function closest<E extends HTMLElement>(event: Event, selector: string): E | null {
  const target = event.target as Element | null;
  return target && target.closest ? target.closest<E>(selector) : null;
}

function toggleIssues(toggle: HTMLElement): void {
  const chips = toggle.parentNode?.querySelector<HTMLElement>('.foms-packing-issue-chips');
  if (!chips) return;
  chips.hidden = !chips.hidden;
  toggle.setAttribute('aria-expanded', chips.hidden ? 'false' : 'true');
}

/** 이미 고른 까닭을 다시 누르면 누락 신고를 거둔다. */
function chooseIssue(chip: HTMLElement): void {
  const li = chip.closest('[data-pf-key]');
  if (!li) return;
  const active = chip.classList.contains('foms-packing-issue-chip--active');
  void post({ updates: [{ key: li.getAttribute('data-pf-key'), issue: active ? null : chip.getAttribute('data-pf-issue') }] });
}

/** 이 창으로 연 주문이 있을 때만 듣는다. */
const CLICKS: ClickTable = [
  ['[data-pf-load]', (hit) => arm(hit as HTMLButtonElement, (loaded) => void post({ loaded }))],
  ['[data-pf-issue-toggle]', toggleIssues],
  ['[data-pf-issue]', chooseIssue],
];

function onClick(event: Event): void {
  // 문서 자체가 눌린 것으로 오면 찾을 단추가 없다.
  if (!(event.target as Element | null)?.closest) return;
  // 목록 창 단추는 막지 않는다. 이 칸만 걷으면 목록 창의 스크립트가 이어서 창을 연다.
  if (closest(event, '[data-foms-packing-trigger]')) {
    leave();
    return;
  }
  const trigger = closest(event, '[data-foms-pf-trigger]');
  if (trigger) {
    event.preventDefault();
    open(trigger);
    return;
  }
  if (state.id) actOnFirst(event, CLICKS);
}

function onChange(event: Event): void {
  const check = closest<HTMLInputElement>(event, '[data-pf-check]');
  const li = check?.closest('[data-pf-key]');
  if (!check || !li || !state.id) return;
  const checked = check.checked;
  li.classList.toggle('foms-packing-row--checked', checked);
  void post({ updates: [{ key: li.getAttribute('data-pf-key'), checked }] });
}

async function addItem(form: HTMLFormElement, fields: AddFields, label: string): Promise<void> {
  const qty = parseInt(fields.qty.value, 10);
  const add: { label: string; qty: number; factory?: number } = { label, qty: qty > 0 ? qty : 1 };
  if (fields.factory) add.factory = Number(fields.factory.value);
  const btn = form.querySelector<HTMLButtonElement>('[type="submit"]');
  form.dataset.submitting = '1';
  holdFocus(sheetEl(), btn);
  if (btn) btn.disabled = true;
  await post({ add });
  form.dataset.submitting = '';
  if (btn) btn.disabled = false;
}

function onSubmit(event: Event): void {
  const form = closest<HTMLFormElement>(event, '[data-pf-add]');
  if (!form) return;
  event.preventDefault();
  // 답을 기다리는 동안 또 누르면 같은 항목이 두 번 들어간다.
  if (form.dataset.submitting === '1') return;
  const fields = form.elements as AddFields;
  const label = fields.label.value.trim();
  if (label) void addItem(form, fields, label);
  else fields.label.focus();
}

const shared = window as SharedWindow;
if (!shared.__FOMS_PF_BOUND) {
  // noqa: FOMS1 — 옛 스크립트와 새 스크립트가 함께 실려도 한쪽만 묶이게 하는 표시
  shared.__FOMS_PF_BOUND = true;
  // 누름은 캡처 단계에서 듣는다. 목록 창의 스크립트가 창을 열기 전에 이 칸을 걷어야 한다.
  document.addEventListener('click', onClick, true); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('change', onChange); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('submit', onSubmit); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
}
