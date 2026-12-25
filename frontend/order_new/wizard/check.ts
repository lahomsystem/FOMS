/** 다음 단계로 넘어가기 전에 빠진 칸을 찾는다. */
import { collectBasic, collectFlags } from './collect';
import { applyAlpineErrors, clearAlpineErrors } from './fill';
import { findFirstEmptyProductCard, revealEmptyProductCard } from './product-cards';

type Errors = Record<string, string>;

function checkBasic(root: Element): Errors {
  const basic = collectBasic(root);
  const errors: Errors = {};
  if (!basic.customer_name) errors.customer_name = "고객명을 입력해주세요.";
  if (!basic.phone) errors.phone = "연락처를 입력해주세요.";
  if (!basic.address) errors.address = "주소를 입력해주세요.";
  return errors;
}

function checkProducts(root: Element): Errors {
  const scan = findFirstEmptyProductCard(root);
  if (scan.count && !scan.firstEmpty) return {};
  if (scan.firstEmpty) revealEmptyProductCard(scan.firstEmpty);
  return { product_name: "제품명을 입력해주세요." };
}

function scrollToCenter(el: Element): void {
  try {
    el.scrollIntoView({ block: "center", behavior: "smooth" });
  } catch {
    el.scrollIntoView(); // 부드럽게 옮기지 못하는 브라우저
  }
}

function checkRegionalType(root: Element): Errors {
  const flags = collectFlags(root);
  if (!flags.regional_order || flags.regional_construction_type) return {};
  const typeEl = root.querySelector("#wiz-regional-construction-type");
  if (typeEl) scrollToCenter(typeEl);
  return { regional_construction_type: "지방주문 구분(하우드/협력사)을 선택해주세요." };
}

function findErrors(root: Element, step: number): Errors {
  if (step === 1) return checkBasic(root);
  if (step === 2) return checkProducts(root);
  if (step === 3) return checkRegionalType(root);
  return {};
}

/** 빠진 칸이 있으면 화면에 모두 알리고 첫 글을 돌려준다. 없으면 빈 글이다. */
export function validateStep(root: Element, step: number): string {
  const errors = findErrors(root, step);
  const [first] = Object.values(errors);
  if (first === undefined) {
    clearAlpineErrors(root);
    return "";
  }
  applyAlpineErrors(root, errors);
  return first;
}
