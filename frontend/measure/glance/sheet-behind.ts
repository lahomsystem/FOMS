/** 아래 창이 열린 동안 뒤 화면을 누를 수 없게 한다. */

/** 아래 창 위에 뜨는 것들. 이것은 눌려야 한다. */
const KEEP = '#global-image-viewer, .offcanvas, .modal, .toast-container';
let inerted: Element[] = [];

function inertOutside(el: Element): void {
  if (el.hasAttribute('inert') || /^(SCRIPT|STYLE|LINK|TEMPLATE|META)$/.test(el.tagName)) return;
  if (el.matches(KEEP)) return;
  // 눌려야 하는 것을 품은 상자는 그 안으로 들어가 나머지만 막는다.
  if (el.querySelector(KEEP)) {
    [...el.children].forEach(inertOutside);
    return;
  }
  el.setAttribute('inert', '');
  inerted.push(el);
}

export function freeBehind(): void {
  inerted.forEach((el) => el.removeAttribute('inert'));
  inerted = [];
}

export function blockBehind(sheet: Element): void {
  freeBehind();
  let node = sheet;
  while (node !== document.body && node.parentElement) {
    const parent = node.parentElement;
    for (const sibling of parent.children) {
      if (sibling !== node) inertOutside(sibling);
    }
    node = parent;
  }
}
