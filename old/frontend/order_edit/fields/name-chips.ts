/** 이름을 하나씩 넣고 빼는 칸. */
import { offer } from '../../shell/hub';
import { erpSplitNamesOutsideParens } from '../shared/names';

interface NameChips {
  box: HTMLElement;
  entry: HTMLInputElement;
  render: () => void;
  names: () => string[];
}

/** 이름을 담아 두는 원래 칸. */
type Source = (HTMLInputElement | HTMLTextAreaElement) & { __fomsNameChips?: NameChips };

interface ValueAccess {
  get(): string;
  set(value: string): void;
}

/** 뱃지 모양으로 바꾼 칸 하나가 함께 쓰는 것. */
interface Field {
  source: Source;
  desc: ValueAccess;
  sep: string;
  markPrimary: boolean;
  box: HTMLElement;
  chips: HTMLElement;
  entry: HTMLInputElement;
}

const SELECTOR = "[data-name-chips]";

// 괄호 밖 쉼표 · 줄바꿈에서만 나눈다. "홍길동(2번, 3번)" 은 한 사람이다.
function splitOutsideParens(text: unknown): string[] {
  return erpSplitNamesOutsideParens(text == null ? "" : String(text), ",\n");
}

function insideParens(text: string): boolean {
  return (String(text).match(/\(/g) || []).length > (String(text).match(/\)/g) || []).length;
}

function splitNames(value: unknown): string[] {
  const raw: unknown[] = Array.isArray(value) ? value : splitOutsideParens(value);
  const names: string[] = [];
  raw.forEach(function (item) {
    const name = String(item == null ? "" : item).trim();
    if (name && names.indexOf(name) === -1) names.push(name);
  });
  return names;
}

function valueDescriptor(el: Element): ValueAccess | null {
  let proto = Object.getPrototypeOf(el);
  while (proto) {
    const desc = Object.getOwnPropertyDescriptor(proto, "value");
    if (desc && desc.get && desc.set) return desc as ValueAccess;
    proto = Object.getPrototypeOf(proto);
  }
  return null;
}

function fire(el: Element): void {
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

function createBox(source: Source): HTMLDivElement {
  const box = document.createElement("div");
  box.className = "foms-name-chips " + source.className.replace(/\berp-autosize-textarea\b|\berp-flex-textarea\b|\bd-none\b/g, "");
  return box;
}

function createEntry(source: Source): HTMLInputElement {
  const entry = document.createElement("input");
  entry.type = "text";
  entry.className = "foms-name-chips__entry";
  entry.id = source.id ? source.id + "-entry" : "";
  entry.autocomplete = "off";
  entry.setAttribute("lang", source.getAttribute("lang") || "ko");
  entry.placeholder = source.getAttribute("placeholder") || "";
  const list = source.getAttribute("list");
  if (list) entry.setAttribute("list", list);
  return entry;
}

/** 뱃지 자리와 적는 칸을 만들어 원래 칸 바로 뒤에 놓고, 원래 칸은 숨긴다. */
function buildField(source: Source, desc: ValueAccess): Field {
  // 한 줄 input 은 값의 줄바꿈을 지워 이름이 붙어 버린다. 줄바꿈 구분자는 textarea 만 쓴다.
  const sep = source.getAttribute("data-name-chips-sep") === "newline" && source.tagName === "TEXTAREA" ? "\n" : ", ";
  const markPrimary = source.hasAttribute("data-name-chips-primary");

  const box = createBox(source);
  const chips = document.createElement("span");
  chips.className = "foms-name-chips__list";
  const entry = createEntry(source);
  box.appendChild(chips);
  box.appendChild(entry);

  if (source.id) {
    document.querySelectorAll<HTMLLabelElement>('label[for="' + source.id + '"]').forEach(function (label) {
      label.htmlFor = entry.id;
    });
  }
  source.classList.add("foms-name-chips__source");
  source.setAttribute("aria-hidden", "true");
  source.tabIndex = -1;
  // 화면에 있는 칸만 바꾸므로 늘 부모가 있다.
  source.parentNode!.insertBefore(box, source.nextSibling);
  return { source: source, desc: desc, sep: sep, markPrimary: markPrimary, box: box, chips: chips, entry: entry };
}

function currentNames(field: Field): string[] {
  return splitNames(field.desc.get.call(field.source));
}

function isLocked(field: Field): boolean {
  return field.source.disabled || field.source.readOnly;
}

function removeButton(field: Field, name: string): HTMLButtonElement {
  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "foms-name-chips__remove";
  remove.setAttribute("aria-label", name + " 빼기");
  remove.textContent = "×";
  remove.addEventListener("click", function (event) {
    event.stopPropagation();
    writeNames(field, currentNames(field).filter(function (n) { return n !== name; }));
    field.entry.focus();
  });
  return remove;
}

function buildChip(field: Field, name: string, primary: boolean): HTMLSpanElement {
  const chip = document.createElement("span");
  chip.className = "foms-name-chips__chip";
  if (primary) {
    chip.classList.add("is-primary");
    chip.title = "대표 담당자";
  }
  const text = document.createElement("span");
  text.className = "foms-name-chips__text";
  text.textContent = name;
  chip.appendChild(text);
  if (!isLocked(field)) chip.appendChild(removeButton(field, name));
  return chip;
}

function drawChips(field: Field): void {
  const { source, entry, chips } = field;
  const names = currentNames(field);
  chips.textContent = "";
  names.forEach(function (name, index) {
    chips.appendChild(buildChip(field, name, field.markPrimary && index === 0 && names.length > 1));
  });
  entry.disabled = !!source.disabled;
  entry.readOnly = !!source.readOnly;
  entry.placeholder = names.length ? "" : source.getAttribute("placeholder") || "";
  field.box.classList.toggle("is-locked", isLocked(field));
}

function writeNames(field: Field, names: string[]): void {
  field.desc.set.call(field.source, splitNames(names).join(field.sep));
  drawChips(field);
  fire(field.source);
}

/** 적던 글을 이름으로 넣는다. */
function commitTyped(field: Field): void {
  const typed = splitNames(field.entry.value);
  field.entry.value = "";
  if (!typed.length) return;
  writeNames(field, currentNames(field).concat(typed));
}

function isListOption(field: Field, value: string): boolean {
  const listId = field.entry.getAttribute("list");
  const list = listId && document.getElementById(listId);
  if (!list) return false;
  return Array.prototype.some.call((list as HTMLDataListElement).options, function (opt: HTMLOptionElement) { return opt.value === value; });
}

/** 다른 스크립트가 원래 칸에 값을 써도 뱃지가 따라오게 한다. */
function followValue(field: Field): void {
  Object.defineProperty(field.source, "value", {
    configurable: true,
    get: function () { return field.desc.get.call(field.source); },
    set: function (v) {
      field.desc.set.call(field.source, splitNames(v).join(field.sep));
      drawChips(field);
    },
  });
}

function bindEntry(field: Field): void {
  const { entry } = field;
  function commit(): void { commitTyped(field); }

  entry.addEventListener("keydown", function (event) {
    if (event.isComposing) return;
    if (event.key === "Enter" || (event.key === "," && !insideParens(entry.value))) {
      event.preventDefault();
      commit();
    } else if (event.key === "Backspace" && !entry.value) {
      const names = currentNames(field);
      if (names.length) writeNames(field, names.slice(0, -1));
    }
  });
  entry.addEventListener("input", function (event) {
    const { inputType } = event as InputEvent;
    if (splitOutsideParens(entry.value).length > 1) {
      commit();
    } else if (inputType === "insertReplacementText" || (!inputType && isListOption(field, entry.value))) {
      commit(); // 목록(datalist)에서 고른 이름
    }
  });
  entry.addEventListener("blur", commit);
}

function enhance(source: Source | null | undefined): NameChips | null | undefined {
  if (!source || source.__fomsNameChips) return source && source.__fomsNameChips;
  const desc = valueDescriptor(source);
  if (!desc) return null;
  const field = buildField(source, desc);
  followValue(field);
  bindEntry(field);
  field.box.addEventListener("click", function (event) {
    if (event.target === field.box || event.target === field.chips) field.entry.focus();
  });
  function render(): void { drawChips(field); }
  new MutationObserver(render).observe(source, { attributes: true, attributeFilter: ["disabled", "readonly"] });

  render();
  source.__fomsNameChips = { box: field.box, entry: field.entry, render: render, names: function () { return currentNames(field); } };
  return source.__fomsNameChips;
}

function enhanceAll(root?: ParentNode | null): void {
  (root || document).querySelectorAll<Source>(SELECTOR).forEach(enhance);
}

export function startNameChips(): void {
  offer('FomsNameChips', { enhance: enhance, enhanceAll: enhanceAll, splitNames: splitNames }, { forOldScripts: true });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { enhanceAll(document); }); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
    enhanceAll(document);
  }
}
