/** 주소 찾기, 연락처 고르기처럼 칸을 거드는 것. */
import { ask } from '../../shell/hub';
import { toast } from '../../shell/shared-scripts';
import type { Field } from '../wizard/types';

interface PostcodeResult {
  roadAddress?: string;
  jibunAddress?: string;
  address?: string;
}

interface Daum {
  Postcode?: new (options: { oncomplete: (data: PostcodeResult) => void }) => { open: () => void };
}

interface Contact {
  name?: string[];
  tel?: string[];
}

type ContactsNavigator = Navigator & {
  contacts?: { select: (properties: string[], options: { multiple: boolean }) => Promise<Contact[] | undefined> };
};

/** 직접 적기를 고르는 칸의 값. */
const CUSTOM = "__custom__";

/** 고르는 칸, 직접 적는 칸, 실제로 저장되는 숨은 칸 한 벌. */
interface Combo {
  sel: HTMLSelectElement;
  stored: HTMLInputElement;
  custom: HTMLInputElement | null;
}

function ready(fn: () => void): void {
  if (document.readyState !== "loading") fn();
  else document.addEventListener("DOMContentLoaded", fn); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
}

/** 값을 넣고, 적은 것처럼 알린다. */
function typeInto(field: Field, value: string): void {
  field.value = value;
  field.dispatchEvent(new Event("input", { bubbles: true }));
}

/* 주소 검색 (Daum 우편번호) */
function bindPostcode(root: Element): void {
  const addrBtn = root.querySelector("[data-wizard-postcode]");
  const addrInput = root.querySelector<HTMLInputElement>("#wiz-address");
  if (!addrBtn) return;
  addrBtn.addEventListener("click", function () {
    const daum = ask<Daum>("daum");
    if (!daum || !daum.Postcode) {
      if (addrInput) addrInput.focus();
      return;
    }
    new daum.Postcode({
      oncomplete: function (data) {
        const addr = data.roadAddress || data.jibunAddress || data.address || "";
        if (addr && addrInput) {
          typeInto(addrInput, addr);
          addrInput.focus();
        }
      },
    }).open();
  });
}

/** 고른 연락처의 전화를 넣고, 이름은 비어 있을 때만 넣는다. */
function fillContact(root: Element, contact: Contact): void {
  const phoneInput = root.querySelector<HTMLInputElement>("#wiz-phone");
  const nameInput = root.querySelector<HTMLInputElement>("#wiz-customer-name");
  if (phoneInput && contact.tel && contact.tel[0]) {
    typeInto(phoneInput, contact.tel[0]);
  }
  if (nameInput && !nameInput.value && contact.name && contact.name[0]) {
    typeInto(nameInput, contact.name[0]);
  }
}

function pickContact(root: Element): void {
  // 단추는 연락처를 고를 수 있는 기기에서만 보이므로 늘 있다.
  (navigator as ContactsNavigator).contacts!
    .select(["name", "tel"], { multiple: false })
    .then(function (list) {
      const c = list && list[0];
      if (c) fillContact(root, c);
    })
    .catch(function () {
      /* 사용자가 취소했거나 권한을 거절하면 아무것도 하지 않는다 */
    });
}

/* 전화부 가져오기 (지원 기기에서만 보인다) */
function bindContacts(root: Element): void {
  const contactsBtn = root.querySelector<HTMLElement>("[data-wizard-contacts]");
  const contactsHint = root.querySelector<HTMLElement>("#wiz-contacts-hint");
  const contacts = (navigator as ContactsNavigator).contacts;
  const supportsContacts = "contacts" in navigator && contacts && typeof contacts.select === "function";
  if (!contactsBtn || !supportsContacts) return;
  contactsBtn.hidden = false;
  if (contactsHint) contactsHint.hidden = false;
  contactsBtn.addEventListener("click", function () {
    pickContact(root);
  });
}

/* 헤더 도움말 */
function bindHelp(root: Element): void {
  const helpBtn = root.querySelector("[data-wizard-help]");
  if (!helpBtn) return;
  helpBtn.addEventListener("click", function () {
    toast("필수 항목(*)을 입력하고 '다음'으로 진행하세요. 입력 내용은 자동 저장됩니다.");
  });
}

function pad2(n: number): string {
  return (n < 10 ? "0" : "") + n;
}

/** 08:30 부터 17:00 까지 30분 간격의 시각을 '직접 입력' 앞에 넣는다. */
function injectTimeOptions(sel: HTMLSelectElement): void {
  const custOpt = sel.querySelector('option[value="__custom__"]');
  for (let t = 8 * 60 + 30; t <= 17 * 60; t += 30) {
    const v = pad2(Math.floor(t / 60)) + ":" + pad2(t % 60);
    const o = document.createElement("option");
    o.value = v;
    o.textContent = v;
    sel.insertBefore(o, custOpt || null);
  }
}

function showCustom({ custom }: Combo, on: boolean): void {
  if (custom) custom.hidden = !on;
}

/** 저장되는 값에 맞춰 보이는 칸을 다시 맞춘다. */
function showStored(combo: Combo): void {
  const { sel, stored, custom } = combo;
  const v = (stored.value || "").trim();
  const isPreset =
    v &&
    Array.prototype.some.call(sel.options, function (o: HTMLOptionElement) {
      return o.value === v && o.value !== CUSTOM;
    });
  if (isPreset) {
    sel.value = v;
    showCustom(combo, false);
  } else if (v) {
    sel.value = CUSTOM;
    if (custom) custom.value = v;
    showCustom(combo, true);
  } else {
    sel.value = "";
    showCustom(combo, false);
  }
}

/** 고른 값을 저장되는 칸에 넣는다. */
function storePicked(combo: Combo): void {
  const { sel, stored, custom } = combo;
  if (sel.value === CUSTOM) {
    showCustom(combo, true);
    typeInto(stored, custom ? custom.value : "");
  } else {
    showCustom(combo, false);
    typeInto(stored, sel.value);
  }
}

/* 고르는 칸(data-combo)과 '직접 입력'. data-combo="time" 이면 시각 목록을 넣는다.
   data-combo-for 는 숨은 칸의 id 이고, 직접 적는 칸의 id 는 거기에 -custom 을 붙인 것이다. */
function bindCombo(sel: HTMLSelectElement): void {
  const target = String(sel.getAttribute("data-combo-for"));
  const stored = document.getElementById(target) as HTMLInputElement | null;
  if (!stored) return;
  const custom = document.getElementById(target + "-custom") as HTMLInputElement | null;
  if (sel.getAttribute("data-combo") === "time") injectTimeOptions(sel);
  const combo: Combo = { sel, stored, custom };

  sel.addEventListener("change", function () {
    storePicked(combo);
    if (sel.value === CUSTOM && custom) custom.focus();
  });
  if (custom) {
    custom.addEventListener("input", function () {
      if (sel.value === CUSTOM) typeInto(stored, custom.value);
    });
  }
  // 저장해 둔 초안을 불러오면 숨은 칸에 change 가 온다. 그때 보이는 칸을 다시 맞춘다.
  stored.addEventListener("change", function () {
    showStored(combo);
  });
  showStored(combo);
}

function sizeTextarea(ta: HTMLTextAreaElement): void {
  ta.style.height = "auto";
  ta.style.height = Math.max(ta.scrollHeight, 44) + "px";
}

/* 내부 · 옵션 · 기타 · 추가 입력 칸은 글에 맞춰 높이가 늘어난다 */
function autosizeTextareas(root: Element): void {
  function sizeAll(): void {
    root.querySelectorAll<HTMLTextAreaElement>("textarea.foms-wizard__autosize").forEach(sizeTextarea);
  }
  root.addEventListener("input", function (e) {
    const field = e.target as HTMLTextAreaElement | null;
    if (field && field.matches && field.matches("textarea.foms-wizard__autosize")) {
      sizeTextarea(field);
    }
  });
  if (typeof MutationObserver === "function") {
    new MutationObserver(sizeAll).observe(root, { childList: true, subtree: true });
  }
  sizeAll();
}

function enrichWhenReady(): void {
  const root = document.getElementById("foms-wizard-root");
  if (!root) return;
  bindPostcode(root);
  bindContacts(root);
  bindHelp(root);
  root.querySelectorAll<HTMLSelectElement>("[data-combo]").forEach(bindCombo);
  autosizeTextareas(root);
}

export function startWizardEnrich(): void {
  ready(enrichWhenReady);
}
