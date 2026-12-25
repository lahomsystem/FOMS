/** 이름을 하나씩 넣고 빼는 칸. */
import { offer } from '../../shell/hub';

const SELECTOR = "[data-name-chips]";

// 괄호 밖 쉼표·줄바꿈에서만 나눈다 — "백재현(2번, 3번)" 은 한 사람(운영 #5579).
function splitOutsideParens(text) {
  const parts = [];
  let buf = "";
  let depth = 0;
  String(text == null ? "" : text).split("").forEach(function (ch) {
    if (ch === "(") depth += 1;
    else if (ch === ")" && depth > 0) depth -= 1;
    if (depth === 0 && (ch === "," || ch === "\n")) {
      parts.push(buf);
      buf = "";
    } else {
      buf += ch;
    }
  });
  parts.push(buf);
  return parts;
}

function insideParens(text) {
  return (String(text).match(/\(/g) || []).length > (String(text).match(/\)/g) || []).length;
}

function splitNames(value) {
  const raw = Array.isArray(value) ? value : splitOutsideParens(value);
  const names = [];
  raw.forEach(function (item) {
    const name = String(item == null ? "" : item).trim();
    if (name && names.indexOf(name) === -1) names.push(name);
  });
  return names;
}

function valueDescriptor(el) {
  let proto = Object.getPrototypeOf(el);
  while (proto) {
    const desc = Object.getOwnPropertyDescriptor(proto, "value");
    if (desc && desc.get && desc.set) return desc;
    proto = Object.getPrototypeOf(proto);
  }
  return null;
}

function fire(el) {
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

function enhance(source) {
  if (!source || source.__fomsNameChips) return source && source.__fomsNameChips;
  const desc = valueDescriptor(source);
  if (!desc) return null;
  // 한 줄 input 은 값의 줄바꿈을 지워 이름이 붙어 버린다 — 줄바꿈 구분자는 textarea 만.
  const sep = source.getAttribute("data-name-chips-sep") === "newline" && source.tagName === "TEXTAREA" ? "\n" : ", ";
  const markPrimary = source.hasAttribute("data-name-chips-primary");

  const box = document.createElement("div");
  box.className = "foms-name-chips " + source.className.replace(/\berp-autosize-textarea\b|\berp-flex-textarea\b|\bd-none\b/g, "");
  const chips = document.createElement("span");
  chips.className = "foms-name-chips__list";
  const entry = document.createElement("input");
  entry.type = "text";
  entry.className = "foms-name-chips__entry";
  entry.id = source.id ? source.id + "-entry" : "";
  entry.autocomplete = "off";
  entry.setAttribute("lang", source.getAttribute("lang") || "ko");
  entry.placeholder = source.getAttribute("placeholder") || "";
  if (source.getAttribute("list")) entry.setAttribute("list", source.getAttribute("list"));
  box.appendChild(chips);
  box.appendChild(entry);

  if (source.id) {
    document.querySelectorAll('label[for="' + source.id + '"]').forEach(function (label) {
      label.htmlFor = entry.id;
    });
  }
  source.classList.add("foms-name-chips__source");
  source.setAttribute("aria-hidden", "true");
  source.tabIndex = -1;
  source.parentNode.insertBefore(box, source.nextSibling);

  function current() {
    return splitNames(desc.get.call(source));
  }

  function locked() {
    return source.disabled || source.readOnly;
  }

  function render() {
    const names = current();
    chips.textContent = "";
    names.forEach(function (name, index) {
      const chip = document.createElement("span");
      chip.className = "foms-name-chips__chip";
      if (markPrimary && index === 0 && names.length > 1) {
        chip.classList.add("is-primary");
        chip.title = "대표 담당자";
      }
      const text = document.createElement("span");
      text.className = "foms-name-chips__text";
      text.textContent = name;
      chip.appendChild(text);
      if (!locked()) {
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "foms-name-chips__remove";
        remove.setAttribute("aria-label", name + " 빼기");
        remove.textContent = "×";
        remove.addEventListener("click", function (event) {
          event.stopPropagation();
          write(current().filter(function (n) { return n !== name; }));
          entry.focus();
        });
        chip.appendChild(remove);
      }
      chips.appendChild(chip);
    });
    entry.disabled = !!source.disabled;
    entry.readOnly = !!source.readOnly;
    entry.placeholder = names.length ? "" : source.getAttribute("placeholder") || "";
    box.classList.toggle("is-locked", locked());
  }

  function write(names) {
    desc.set.call(source, splitNames(names).join(sep));
    render();
    fire(source);
  }

  function commit() {
    const typed = splitNames(entry.value);
    entry.value = "";
    if (!typed.length) return;
    write(current().concat(typed));
  }

  function isListOption(value) {
    const listId = entry.getAttribute("list");
    const list = listId && document.getElementById(listId);
    if (!list) return false;
    return Array.prototype.some.call(list.options, function (opt) { return opt.value === value; });
  }

  Object.defineProperty(source, "value", {
    configurable: true,
    get: function () { return desc.get.call(source); },
    set: function (v) {
      desc.set.call(source, splitNames(v).join(sep));
      render();
    },
  });

  entry.addEventListener("keydown", function (event) {
    if (event.isComposing) return;
    if (event.key === "Enter" || (event.key === "," && !insideParens(entry.value))) {
      event.preventDefault();
      commit();
    } else if (event.key === "Backspace" && !entry.value) {
      const names = current();
      if (names.length) write(names.slice(0, -1));
    }
  });
  entry.addEventListener("input", function (event) {
    if (splitOutsideParens(entry.value).length > 1) {
      commit();
    } else if (event.inputType === "insertReplacementText" || (!event.inputType && isListOption(entry.value))) {
      commit(); // 목록(datalist)에서 고른 이름
    }
  });
  entry.addEventListener("blur", commit);
  box.addEventListener("click", function (event) {
    if (event.target === box || event.target === chips) entry.focus();
  });
  new MutationObserver(render).observe(source, { attributes: true, attributeFilter: ["disabled", "readonly"] });

  render();
  source.__fomsNameChips = { box: box, entry: entry, render: render, names: current };
  return source.__fomsNameChips;
}

function enhanceAll(root) {
  (root || document).querySelectorAll(SELECTOR).forEach(enhance);
}

export function startNameChips(): void {
  offer('FomsNameChips', { enhance: enhance, enhanceAll: enhanceAll, splitNames: splitNames }, { forOldScripts: true });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { enhanceAll(document); });
  } else {
    enhanceAll(document);
  }
}
