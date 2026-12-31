/** 저장한 상차지로 같은 주문의 단추와 칩을 다시 칠한다. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';
import type { MovedRefs } from '../item-workers/refs-event';
import type { Loads } from './buttons';
import { ALL_BUTTON, BOTH_BUTTON, PICK, all, ofOrder, paint, placeOf, placesOf, refOf, refsOf, turn } from './buttons';

/** 저장한 뒤 서버가 돌려준 값. */
export interface SavedLoad {
  version?: number | null;
  /** 저장하면서 바뀐 품목 참조. */
  item_refs?: MovedRefs | null;
  item_load?: Loads | null;
  /** 다른 날 나가는 제품까지 센 주문 전체의 상차지. */
  load_places?: number[] | null;
}

export const chipsHtml = (places: readonly number[]): Html[] => places.map((place) =>
  html`<span class="ship-load-chip is-f${place}" data-load-chip data-load-place="${place}" title="${place}공장에서 싣기"><i class="ship-load__ico is-s13" aria-hidden="true"></i>${place}</span>`);

const newRef = (ref: string, moved: MovedRefs): string => moved[ref] || ref;

/** 단추가 든 품목 참조를 새것으로 바꾼다. */
export function fixRefs(orderId: string, moved: MovedRefs): void {
  for (const button of all(ofOrder(orderId, PICK, BOTH_BUTTON))) button.setAttribute('data-load-ref', newRef(refOf(button), moved));
  for (const button of all(ofOrder(orderId, ALL_BUTTON))) {
    const refs = (button.getAttribute('data-load-refs') ?? '').split(',');
    button.setAttribute('data-load-refs', refs.map((ref) => newRef(ref, moved)).join(','));
  }
}

function repaintButtons(orderId: string, loads: Loads, places: readonly number[]): void {
  for (const button of all(ofOrder(orderId, PICK, BOTH_BUTTON))) {
    const load = loads[refOf(button)];
    if (load != null) paint(button, Number(load));
    button.removeAttribute('data-load-orig');
  }
  for (const button of all(ofOrder(orderId, ALL_BUTTON))) turn(button, places.includes(placeOf(button)));
}

/** 줄마다 적어 둔 판 번호 · 상차지 · 제품 수를 고친다. */
function rewriteRows(orderId: string, written: Record<string, string | null>): void {
  for (const element of all(ofOrder(orderId))) {
    for (const [name, value] of Object.entries(written)) {
      const isKept = name === 'data-version' && element.hasAttribute('data-names-old');
      if (value !== null && element.hasAttribute(name) && !isKept) element.setAttribute(name, value);
    }
  }
}

/** 화면에는 그날 나가는 제품만 있으니 상차지도 그 제품으로 센다. 셀 것이 없으면 주문 전체의 값을 쓴다. */
export function repaint(orderId: string, { version, item_refs, item_load, load_places }: SavedLoad): void {
  const loads = item_load ?? {};
  fixRefs(orderId, item_refs ?? {});
  const allButton = document.querySelector(ofOrder(orderId, ALL_BUTTON));
  const dayRefs = allButton ? refsOf(allButton) : Object.keys(loads);
  const dayPlaces = placesOf(dayRefs.map((ref) => Number(loads[ref])));
  const places = dayPlaces.length ? dayPlaces : load_places ?? [];
  repaintButtons(orderId, loads, places);
  for (const chips of all(ofOrder(orderId, '[data-load-chips]'))) setHtml(chips, html`${chipsHtml(places)}`);
  rewriteRows(orderId, {
    'data-version': version == null ? null : String(version),
    'data-load-places': places.join(','),
    'data-load-n': String(dayRefs.length),
  });
  for (const note of all('[data-load-note]')) if (note.closest(ofOrder(orderId))) note.hidden = true;
}
