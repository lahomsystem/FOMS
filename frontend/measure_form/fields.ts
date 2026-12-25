/** 글 · 고르기 · 체크 · 금액 칸을 그린다. */
import { escapeHtml, formatWon } from './amounts';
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
  /** select 태그에 그대로 붙일 속성. */
  attr?: string;
}

/** 바꿀 수 없는 체크 칸과 그 까닭. */
export interface CheckLock {
  disabled?: boolean;
  title?: string;
}

/** 칸을 여는 태그와 이름표. 닫는 태그는 부른 쪽이 붙인다. */
function fieldOpening(label: string, opts: FieldOptions): string {
  const full = opts.full ? " foms-tmf__ffield--full" : "";
  return (
    '<div class="foms-tmf__ffield' +
    full +
    '"><label class="foms-tmf__flabel">' +
    escapeHtml(label) +
    "</label>"
  );
}

export function textField(label: string, fieldKey: string, value: unknown, opts?: TextOptions): string {
  opts = opts || {};
  const mode = opts.inputmode ? ' inputmode="' + opts.inputmode + '"' : "";
  const type = opts.type ? opts.type : "text";
  const ph = opts.placeholder ? ' placeholder="' + escapeHtml(opts.placeholder) + '"' : "";
  const hidden = opts.hidden ? " hidden" : "";
  return (
    fieldOpening(label, opts) +
    '<input class="foms-tmf__finput" type="' +
    type +
    '" autocomplete="off"' +
    mode +
    ' data-tmf-field="' +
    fieldKey +
    '" value="' +
    escapeHtml(value) +
    '"' +
    ph +
    hidden +
    "></div>"
  );
}

export function textAreaField(label: string, fieldKey: string, value: unknown, opts?: TextAreaOptions): string {
  opts = opts || {};
  const ph = opts.placeholder ? ' placeholder="' + escapeHtml(opts.placeholder) + '"' : "";
  return (
    fieldOpening(label, opts) +
    '<textarea class="foms-tmf__textarea" rows="' +
    (opts.rows || 2) +
    '" data-tmf-field="' +
    fieldKey +
    '"' +
    ph +
    (opts.readonly ? " readonly" : "") +
    ">" +
    escapeHtml(value) +
    "</textarea>" +
    (opts.note ? '<span class="foms-tmf__flabel" data-tmf-note>' + escapeHtml(opts.note) + "</span>" : "") +
    "</div>"
  );
}

export function selectField(
  label: string,
  fieldKey: string,
  value: unknown,
  options: readonly (readonly string[])[],
  opts?: SelectOptions,
): string {
  opts = opts || {};
  const disabled = opts.disabled ? " disabled" : "";
  const extraAttr = opts.attr ? " " + opts.attr : "";
  const optsHtml = options
    .map(function (o) {
      const sel = String(o[0]) === String(value == null ? "" : value) ? " selected" : "";
      return '<option value="' + escapeHtml(o[0]) + '"' + sel + ">" + escapeHtml(o[1]) + "</option>";
    })
    .join("");
  return (
    fieldOpening(label, opts) +
    '<select class="foms-tmf__finput"' +
    (fieldKey ? ' data-tmf-field="' + fieldKey + '"' : "") +
    extraAttr +
    disabled +
    ">" +
    optsHtml +
    "</select></div>"
  );
}

export function checkboxField(label: string, fieldKey: string, checked: boolean, opts?: CheckLock): string {
  opts = opts || {};
  // 바꿀 수 없는 사람에게도 칸은 그대로 보여 주고 누르지만 못하게 한다. 칸을 빼면 저장할 때 값이 사라진다.
  const lock = opts.disabled
    ? ' title="' + escapeHtml(opts.title || "변경 권한이 없습니다.") + '"'
    : "";
  return (
    '<label class="foms-tmf__check"' +
    lock +
    '><input type="checkbox" data-tmf-field="' +
    fieldKey +
    '"' +
    (checked ? " checked" : "") +
    (opts.disabled ? " disabled" : "") +
    '><span>' +
    escapeHtml(label) +
    "</span></label>"
  );
}

export function amountField(label: string, amountKey: string, value: Loose, opts?: FieldOptions): string {
  opts = opts || {};
  const ph = opts.placeholder ? ' placeholder="' + escapeHtml(opts.placeholder) + '"' : "";
  return (
    fieldOpening(label, opts) +
    '<input class="foms-tmf__finput foms-tmf__finput--amount" type="text" inputmode="numeric" autocomplete="off" data-tmf-amount="' +
    amountKey +
    '" value="' +
    escapeHtml(Number(value) > 0 ? formatWon(value) : "") +
    '"' +
    ph +
    "></div>"
  );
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
): string {
  const ctrl = scheduleTimeControl(scheduleValue(group, "time"));
  return (
    selectField(label, selectKey, ctrl.select, TIME_SELECT_OPTIONS) +
    '<div class="foms-tmf__ffield" data-tmf-time-direct="' +
    group +
    '"' +
    (ctrl.isDirect ? "" : " hidden") +
    ">" +
    '<label class="foms-tmf__flabel">' +
    escapeHtml(label + " (직접 입력)") +
    "</label>" +
    '<input class="foms-tmf__finput" type="text" autocomplete="off" data-tmf-field="' +
    directKey +
    '" value="' +
    escapeHtml(ctrl.direct) +
    '" placeholder="예: 09:30"></div>'
  );
}
