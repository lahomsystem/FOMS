/** 원래 칸을 태블릿 틀로 옮기고, 화면을 돌리면 제자리로 돌려놓는다. */
import { slot } from './parts';

interface Place {
  node: Element;
  parent: Node;
  next: Node | null;
}

const moved: Place[] = [];

function moveInto(node: Element | null | undefined, target: Element): void {
  if (!node?.parentNode || node.parentNode === target) return;
  moved.push({ node, parent: node.parentNode, next: node.nextSibling });
  target.append(node);
}

const groupOf = (id: string, selector = '.mb-3'): Element | null | undefined => document.getElementById(id)?.closest(selector);

export function dock(): void {
  moveInto(groupOf('customerName'), slot('cust'));
  moveInto(document.querySelector('.wdcalculator-main-scroll a[href*="product"]'), slot('settings'));
  moveInto(groupOf('globalCouponValue'), slot('disc'));
  moveInto(groupOf('shippingCost'), slot('shipcost'));
  moveInto(groupOf('shippingIncluded'), slot('shipincl'));
  moveInto(document.getElementById('estimatesListContainer'), slot('est'));
  moveInto(groupOf('wdUnitPriceMetaToggle', '.wd-unit-price-toggle-wrap'), slot('unittoggle'));
  moveInto(document.querySelector('.saved-estimates-sidebar .saved-estimates-card'), slot('saved'));
}

/** 옮긴 차례를 거꾸로 밟아야 옆에 있던 것을 기준으로 제자리를 찾는다. */
export function undock(): void {
  for (const { node, parent, next } of moved.splice(0).reverse()) {
    parent.insertBefore(node, next?.parentNode === parent ? next : null);
  }
}
