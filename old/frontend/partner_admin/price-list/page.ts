/** 지금 열린 단가표 화면의 자리와 상태, 화면 위쪽에 띄우는 알림 글. */
import { el } from '../lib/dom';
import type { Imported, Sheet, Version, VersionDetail } from './model';

interface State {
  versions: Version[];
  /** 지금 쓰는 판. */
  active: VersionDetail | null;
  /** 골라서 보고 있는 판. */
  viewing: VersionDetail | null;
  /** 화면에서 고치는 사본. */
  sheet: Sheet | null;
  editing: boolean;
  dirty: boolean;
  /** 고른 줄. 카테고리, 줄, 계산 정보의 자리 번호다. */
  sel: { ci: number; ri: number; ii: number } | null;
  imported: Imported | null;
}

let root: HTMLElement;

export let api = '';

export const state: State = { versions: [], active: null, viewing: null, sheet: null, editing: false, dirty: false, sel: null, imported: null };

/** 화면을 켤 때 맨 먼저 부른다. 그 뒤로는 이 화면 안에서만 자리를 찾는다. */
export function readPage(found: HTMLElement): void {
  root = found;
  api = root.getAttribute('data-api-url') ?? '';
}

export const $ = function <T extends HTMLElement = HTMLElement>(sel: string): T { return root.querySelector<T>(sel) as T; };

export function status(text: string, kind?: 'dirty'): void {
  $('[data-pl-status]').textContent = text || '';
  $('[data-pl-status]').className = 'foms-pl__status small' + (kind ? ' foms-pl__status--dirty' : '');
}

/** 알림 상자를 띄운다. 글을 비우면 감춘다. 고칠 곳이 둘보다 적으면 목록은 따로 보이지 않는다. */
export function message(kind: string | null, text?: string, list?: string[]): void {
  const box = $('[data-pl-message]');
  box.textContent = '';
  if (!text) { box.className = 'alert d-none foms-pl__message'; return; }
  box.className = 'alert foms-pl__message alert-' + kind;
  box.appendChild(el('div', 'fw-bold', text));
  const ul = box.appendChild(el('ul', 'mb-0 small'));
  (list && list.length > 1 ? list : []).forEach(function (t) { ul.appendChild(el('li', null, t)); });
}
