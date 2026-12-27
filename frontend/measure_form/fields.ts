/** 글 · 고르기 · 체크 · 금액 칸을 그린다. */
import { html } from '../shell/html';
import type { Html } from '../shell/html';
import { formatWon } from './amounts';
import { TIME_PRESETS, TIME_SELECT_OPTIONS } from './choices';
import type { Loose } from './model';
import { scheduleValue } from './order-values';

interface FieldOptions {
  /** 한 줄을 다 쓰는 칸. */
  full?: boolean;
  placeholder?: string;
}

interface TextOptions extends FieldOptions {
  inputmode?: string;
  type?: string;
  hidden?: boolean;
}

interface TextAreaOptions extends FieldOptions {
  rows?: number;
  readonly?: boolean;
  /** 칸 아래에 붙는 안내 글. */
  note?: string;
}

interface SelectOptions extends FieldOptions {
  disabled?: boolean;
}

/** 바꿀 수 없는 체크 칸과 그 까닭. */
export interface CheckLock {
  disabled?: boolean;
  title?: string;
}

/** 이름표와 그 아래 적는 칸 하나. */
function field(label: string, opts: FieldOptions, control: Html): Html {
  return html`<div class="foms-tmf__ffield${opts.full ? " foms-tmf__ffield--full" : ""}">
    <label class="foms-tmf__flabel">${label}</label>
    ${control}
  </div>`;
}

function placeholderAttr(opts: FieldOptions): Html | string {
  return opts.placeholder ? html` placeholder="${opts.placeholder}"` : "";
}

export function textField(label: string, fieldKey: string, value: unknown, opts: TextOptions = {}): Html {
  const mode = opts.inputmode ? html` inputmode="${opts.inputmode}"` : "";
  const more = html`${placeholderAttr(opts)}${opts.hidden ? " hidden" : ""}`;
  return field(label, opts, html`<input class="foms-tmf__finput" type="${opts.type || "text"}" autocomplete="off"${mode}
    data-tmf-field="${fieldKey}" value="${String(value ?? "")}"${more}>`);
}

export function textAreaField(label: string, fieldKey: string, value: unknown, opts: TextAreaOptions = {}): Html {
  const more = html`${placeholderAttr(opts)}${opts.readonly ? " readonly" : ""}`;
  return field(label, opts, html`
    <textarea class="foms-tmf__textarea" rows="${opts.rows || 2}" data-tmf-field="${fieldKey}"${more}>${String(value ?? "")}</textarea>
    ${opts.note ? html`<span class="foms-tmf__flabel" data-tmf-note>${opts.note}</span>` : ""}`);
}

export function selectField(
  label: string,
  fieldKey: string,
  value: unknown,
  options: readonly (readonly [value: string, label: string])[],
  opts: SelectOptions = {},
): Html {
  const chosen = String(value ?? "");
  const key = fieldKey ? html` data-tmf-field="${fieldKey}"` : "";
  return field(label, opts, html`<select class="foms-tmf__finput"${key}${opts.disabled ? " disabled" : ""}>
    ${options.map(([one, name]) => html`<option value="${one}"${one === chosen ? " selected" : ""}>${name}</option>`)}
  </select>`);
}

export function checkboxField(label: string, fieldKey: string, checked: boolean, opts: CheckLock = {}): Html {
  // 바꿀 수 없는 사람에게도 칸은 그대로 보여 주고 누르지만 못하게 한다. 칸을 빼면 저장할 때 값이 사라진다.
  const lock = opts.disabled ? html` title="${opts.title || "변경 권한이 없습니다."}"` : "";
  const marks = (checked ? " checked" : "") + (opts.disabled ? " disabled" : "");
  return html`<label class="foms-tmf__check"${lock}>
    <input type="checkbox" data-tmf-field="${fieldKey}"${marks}>
    <span>${label}</span>
  </label>`;
}

export function amountField(label: string, amountKey: string, value: Loose, opts: FieldOptions = {}): Html {
  return field(label, opts, html`<input class="foms-tmf__finput foms-tmf__finput--amount" type="text" inputmode="numeric" autocomplete="off"
    data-tmf-amount="${amountKey}" value="${Number(value) > 0 ? formatWon(value) : ""}"${placeholderAttr(opts)}>`);
}

/** 저장된 시간이 고르기에 있으면 그것을 고르고, 없으면 직접 입력으로 보여 준다. */
function scheduleTimeControl(stored: unknown): { select: string; direct: string; isDirect: boolean } {
  const s = String(stored || "").trim();
  if (!s) return { select: "", direct: "", isDirect: false };
  if (TIME_PRESETS.indexOf(s) !== -1) return { select: s, direct: "", isDirect: false };
  return { select: "__direct__", direct: s, isDirect: true };
}

export function timeControlGroup(
  label: string,
  selectKey: string,
  directKey: string,
  group: "measurement" | "construction",
): Html {
  const ctrl = scheduleTimeControl(scheduleValue(group, "time"));
  return html`${selectField(label, selectKey, ctrl.select, TIME_SELECT_OPTIONS)}
    <div class="foms-tmf__ffield" data-tmf-time-direct="${group}"${ctrl.isDirect ? "" : " hidden"}>
      <label class="foms-tmf__flabel">${label} (직접 입력)</label>
      <input class="foms-tmf__finput" type="text" autocomplete="off" data-tmf-field="${directKey}" value="${ctrl.direct}" placeholder="예: 09:30">
    </div>`;
}
