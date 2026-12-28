/** 뺄 폭과 이유를 적는 칸. 자수와 금액은 저장해야 서버가 내고, 치는 동안에는 뺀 가로만 미리 보인다. */
import { el } from '../lib/dom';
import { icon } from './icon';
import { won, type Page } from './page';
import type { Line } from './types';
import { drafts, endCompose, isComposing, isSaving, saveWidth, startCompose, whenIdle, type Draft } from './width-save';

type Panel = { line: Line; wide: number | null; saved: Draft; minus: HTMLInputElement; reason: HTMLInputElement; calc: HTMLElement };

export function widthPanel(page: Page, line: Line, wide: number | null): HTMLElement {
  const row = el('tr', 'foms-pse__adj');
  row.setAttribute('data-pse-wref', line.ref);
  const cell = row.appendChild(el('td'));
  cell.colSpan = 6;
  const box = cell.appendChild(el('div', 'foms-pse__adjbox'));
  box.appendChild(el('span', null, '도면 가로 ' + (wide == null ? '(알 수 없음)' : won(wide))));
  const panel = addFields(box, line, wide);
  const send = function (): Promise<void> { return sendPanel(page, panel); };
  listen(panel, send);
  preview(panel);
  box.appendChild(chips(page, panel, send));
  box.appendChild(el('span', 'foms-pse__grow'));
  box.appendChild(icon('cog', '단추 고치기', function () {
    window.open(page.root.getAttribute('data-presets-url') + '?org=' + encodeURIComponent(page.stmt.partner_org_id || ''), '_blank', 'noopener');
  }));
  const clear = el('button', 'foms-ps__btn', '빼지 않음');
  clear.type = 'button';
  clear.addEventListener('click', function () { fill(panel, '', ''); send(); });
  box.appendChild(clear);
  return row;
}

function addFields(box: HTMLElement, line: Line, wide: number | null): Panel {
  const saved = { minus: String(line.width_minus || ''), reason: line.width_reason || '' };
  const now = drafts[line.ref] || saved;
  const minus = field(box, '빼기', 'foms-pse__wnum', 'minus');
  minus.type = 'number';
  minus.min = '0';
  minus.step = '10';
  minus.value = now.minus;
  const reason = field(box, '이유 (협력사에게 보임)', 'foms-pse__wtxt', 'reason');
  reason.maxLength = 40;
  reason.value = now.reason;
  const calc = box.appendChild(el('span', 'foms-pse__wcalc'));
  const wait = box.appendChild(el('span', 'text-muted small', '저장 중…'));
  wait.setAttribute('data-pse-wbusy', '');
  wait.hidden = !isSaving(line.ref);
  return { line, wide, saved, minus, reason, calc };
}

function field(box: HTMLElement, label: string, className: string, name: string): HTMLInputElement {
  const wrap = box.appendChild(el('label', 'foms-pse__wf'));
  wrap.appendChild(el('span', null, label));
  const node = wrap.appendChild(el('input', 'foms-pse__input ' + className));
  node.setAttribute('data-pse-w', name);
  return node;
}

function listen(panel: Panel, send: () => Promise<void>): void {
  const { minus, reason, line } = panel;
  const show = function (): void { preview(panel); };
  reason.addEventListener('compositionstart', function () { startCompose(line.ref); });
  reason.addEventListener('compositionend', function () { endCompose(line.ref); });
  reason.addEventListener('blur', function () { endCompose(line.ref); });
  minus.addEventListener('input', show);
  reason.addEventListener('input', show);
  minus.addEventListener('change', send);
  reason.addEventListener('change', send);
}

function fill(panel: Panel, minus: string, reason: string): void {
  panel.minus.value = minus;
  panel.reason.value = reason;
}

function minusOf(panel: Panel): number { return panel.minus.value.trim() === '' ? 0 : Number(panel.minus.value); }

function sameMinus(panel: Panel): boolean { return minusOf(panel) === Number(panel.saved.minus || 0); }

function unchanged(panel: Panel): boolean { return sameMinus(panel) && panel.reason.value.trim() === panel.saved.reason; }

/** 치는 중인 값을 담아 두고 뺀 가로를 보인다. */
function preview(panel: Panel): void {
  const { line, wide, calc } = panel;
  if (unchanged(panel)) delete drafts[line.ref];
  else drafts[line.ref] = { minus: panel.minus.value, reason: panel.reason.value };
  const minus = minusOf(panel);
  if (wide == null || !(minus >= 0)) {
    calc.textContent = '';
    return;
  }
  calc.textContent = '= 계산 가로 ' + won(wide - minus) + (sameMinus(panel) ? ' → ' + line.qty + ' 자' : ' → 저장하면 자수를 셉니다');
}

async function sendPanel(page: Page, panel: Panel): Promise<void> {
  const { ref } = panel.line;
  if (isComposing(ref)) await whenIdle(ref); // 한글 조합이 끝난 값을 보낸다
  preview(panel);
  if (!isSaving(ref) && unchanged(panel)) return;
  await saveWidth(page, panel.line, minusOf(panel), panel.reason.value.trim());
}

/** 협력사마다 정해 둔 폭을 한 번에 넣는 단추. */
function chips(page: Page, panel: Panel, send: () => Promise<void>): HTMLElement {
  const { line } = panel;
  const group = el('span', 'foms-pse__chips');
  (page.stmt.width_presets || []).filter(function (p) { return !p.product || p.product === line.name; }).forEach(function (p) {
    const on = Number(line.width_minus || 0) === p.minus && (line.width_reason || '') === p.name;
    const chip = el('button', 'foms-pse__chip' + (on ? ' is-on' : ''), p.name + ' −' + won(p.minus));
    chip.type = 'button';
    chip.addEventListener('click', function () { fill(panel, String(p.minus), p.name); send(); });
    group.appendChild(chip);
  });
  return group;
}
