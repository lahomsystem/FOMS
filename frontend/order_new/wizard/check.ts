/** 다음 단계로 넘어가기 전에 빠진 칸을 찾는다. */
import { collectBasic, collectFlags } from './collect';
import { applyAlpineErrors, clearAlpineErrors } from './fill';
import { findFirstEmptyProductCard, revealEmptyProductCard } from './product-cards';

export function validateStep(root, step) {
  const errors = {};
  if (step === 1) {
    const basic = collectBasic(root);
    if (!basic.customer_name) {
      errors.customer_name = "고객명을 입력해주세요.";
    }
    if (!basic.phone) {
      errors.phone = "연락처를 입력해주세요.";
    }
    if (!basic.address) {
      errors.address = "주소를 입력해주세요.";
    }
  }
  if (step === 2) {
    const scan = findFirstEmptyProductCard(root);
    if (!scan.count || scan.firstEmpty) {
      errors.product_name = "제품명을 입력해주세요.";
      if (scan.firstEmpty) {
        revealEmptyProductCard(scan.firstEmpty);
      }
    }
  }
  if (step === 3) {
    const flags = collectFlags(root);
    if (flags.regional_order && !flags.regional_construction_type) {
      errors.regional_construction_type = "지방주문 구분(하우드/협력사)을 선택해주세요.";
      const typeEl = root.querySelector("#wiz-regional-construction-type");
      if (typeEl) {
        try {
          typeEl.scrollIntoView({ block: "center", behavior: "smooth" });
        } catch (e) {
          typeEl.scrollIntoView();
        }
      }
    }
  }
  if (Object.keys(errors).length) {
    applyAlpineErrors(root, errors);
    return errors[Object.keys(errors)[0]];
  }
  clearAlpineErrors(root);
  return "";
}
