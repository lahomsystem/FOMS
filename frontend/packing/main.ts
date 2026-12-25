/**
 * 포장 단추를 누르면 체크 목록 창을 연다. 출고 · 시공 · 생산 화면에 끼는 조각이라 화면 뿌리 없이 문서에서 듣는다.
 * 공장마다 나눈 창의 스크립트도 문서에서 같은 창의 누름을 듣는다.
 */
import { armDepart } from './list/depart';
import { openSheet, postPacking, submitDepart } from './list/sheet';

type SharedWindow = Window & {
  /** 참이면 이미 누군가 묶었다. 또 묶으면 단추가 두 번 눌린다. */
  __FOMS_PACKING_BOUND?: boolean;
};

function closest<E extends HTMLElement>(event: Event, selector: string): E | null {
  return (event.target as Element).closest<E>(selector);
}

function toggleIssues(toggle: HTMLElement): void {
  const chips = toggle.closest('.foms-packing-row')?.querySelector<HTMLElement>('[data-foms-packing-issue-chips]');
  if (!chips) return;
  const show = chips.hidden;
  chips.hidden = !show;
  toggle.setAttribute('aria-expanded', show ? 'true' : 'false');
}

/** 이미 고른 까닭을 다시 누르면 누락 신고를 거둔다. */
function chooseIssue(chip: HTMLElement): void {
  const row = chip.closest<HTMLElement>('.foms-packing-row');
  if (!row) return;
  const isActive = chip.classList.contains('foms-packing-issue-chip--active');
  const issue = isActive ? null : chip.getAttribute('data-foms-packing-issue-chip');
  void postPacking({ updates: [{ key: row.dataset.key, issue }] });
}

/** 위에서부터 찾아 처음 맞는 것 하나만 한다. */
const CLICKS: [selector: string, act: (hit: HTMLElement) => void][] = [
  ['[data-foms-packing-trigger]', openSheet],
  ['[data-foms-packing-depart]', (hit) => armDepart(hit as HTMLButtonElement, submitDepart)],
  ['[data-foms-packing-issue-toggle]', toggleIssues],
  ['[data-foms-packing-issue-chip]', chooseIssue],
];

function onClick(event: Event): void {
  for (const [selector, act] of CLICKS) {
    const hit = closest(event, selector);
    if (hit) {
      event.preventDefault();
      act(hit);
      return;
    }
  }
}

function onChange(event: Event): void {
  const check = closest<HTMLInputElement>(event, '[data-foms-packing-check]');
  if (!check) return;
  const row = check.closest<HTMLElement>('.foms-packing-row');
  if (!row) return;
  const checked = check.checked;
  row.classList.toggle('foms-packing-row--checked', checked);
  void postPacking({ updates: [{ key: row.dataset.key, checked }] }).then((ok) => {
    if (!ok) check.checked = !checked;
  });
}

function quantityOf(input: HTMLInputElement | null): number {
  const qty = input ? parseInt(input.value, 10) : 1;
  return !qty || qty < 1 ? 1 : qty;
}

async function addItem(form: HTMLElement, labelInput: HTMLInputElement, label: string): Promise<void> {
  const qtyInput = form.querySelector<HTMLInputElement>('[name="qty"]');
  const submitBtn = form.querySelector<HTMLButtonElement>('[type="submit"]');
  const qty = quantityOf(qtyInput);
  form.dataset.submitting = '1';
  if (submitBtn) submitBtn.disabled = true;
  const ok = await postPacking({ add: { label, qty } });
  form.dataset.submitting = '';
  if (submitBtn) submitBtn.disabled = false;
  if (!ok) return;
  labelInput.value = '';
  if (qtyInput) qtyInput.value = '1';
  labelInput.focus();
}

function onSubmit(event: Event): void {
  const form = closest(event, '[data-foms-packing-add]');
  if (!form) return;
  event.preventDefault();
  // 답을 기다리는 동안 또 누르면 같은 항목이 두 번 들어간다.
  if (form.dataset.submitting === '1') return;
  const labelInput = form.querySelector<HTMLInputElement>('[name="label"]');
  const label = labelInput ? labelInput.value.trim() : '';
  if (labelInput && label) void addItem(form, labelInput, label);
  else labelInput?.focus();
}

const shared = window as SharedWindow;
if (!shared.__FOMS_PACKING_BOUND) {
  // noqa: FOMS1 — 옛 스크립트와 새 스크립트가 함께 실려도 한쪽만 묶이게 하는 표시
  shared.__FOMS_PACKING_BOUND = true;
  document.addEventListener('click', onClick);
  document.addEventListener('change', onChange);
  document.addEventListener('submit', onSubmit);
}
