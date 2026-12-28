/**
 * 태블릿을 돌려 PC 폼과 모바일 폼의 경계를 넘을 때 쓰던 값을 잃지 않게 한다.
 * 고친 것이 없으면 새로 고쳐 맞는 폼을 받고, 있으면 지금 폼을 그대로 두고 저장한 뒤에 바꾼다.
 */
import { ask } from '../../shell/hub';

/** 모바일 폼을 쓰는 너비. 화면 CSS 와 주문서 틀의 스크립트가 쓰는 조건과 한 글자도 다르면 안 된다. 다르면 남은 폼이 모양 없이 보인다. */
const GATE =
  '(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))';

const mobileWidth = (): MediaQueryList => window.matchMedia(GATE);

/** 저장할 때까지 지금 폼을 그대로 두기로 했는가. */
let frozen = false;

/** 저장하지 않은 수정이 있는가. 저절로 저장하기가 없으면 없는 것으로 본다. */
function isDirtyNow(): boolean {
  return !!ask<{ isDirty?: () => boolean }>('fomsErpAutosave')?.isDirty?.();
}

/** 쓰던 내용은 그대로이고 저장하면 화면이 바뀐다고 알린다. 저장할 때까지 폼이 화면과 맞지 않으므로 닫는 단추를 두지 않는다. */
function showFreezeBanner(): void {
  if (document.getElementById('erp-cohort-freeze-banner')) {
    return;
  }
  const host =
    document.querySelector('.erp-order-mobile-form') ||
    document.querySelector('.foms-page-form') ||
    document.body;
  const banner = document.createElement('div');
  banner.id = 'erp-cohort-freeze-banner';
  banner.className = 'alert alert-warning erp-cohort-freeze-banner';
  banner.setAttribute('role', 'alert');
  banner.setAttribute('aria-live', 'assertive');
  banner.textContent =
    '화면 방향이 바뀌었습니다. ' +
    '입력 중인 내용은 그대로 유지됩니다 — ' +
    '저장하면 새 화면으로 전환됩니다.';
  host.insertBefore(banner, host.firstChild);
}

/** 화면을 돌려 경계를 넘었을 때 부른다. 화면 자판이 올라온 것으로는 불리지 않는다. */
function onCohortChange(): void {
  if (frozen) {
    return;
  }
  if (isDirtyNow()) {
    frozen = true;
    document.documentElement.classList.add('foms-erp-cohort-frozen');
    showFreezeBanner();
    return;
  }
  window.location.reload();
}

export function startOrderCohort(): void {
  if ((window as { __ERP_COHORT_CTRL_BOUND?: boolean }).__ERP_COHORT_CTRL_BOUND) {
    return;
  }

  // 두 폼을 함께 싣는 주문서에서만 지켜본다. 이때는 이미 하나만 남아 있다.
  if (
    !document.getElementById('erp-order-form-legacy') &&
    !document.getElementById('erp-order-form-mobile')
  ) {
    return;
  }

  (window as { __ERP_COHORT_CTRL_BOUND?: boolean }).__ERP_COHORT_CTRL_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시

  const width = mobileWidth();
  if (typeof width.addEventListener === 'function') {
    width.addEventListener('change', onCohortChange);
  } else {
    // 사파리 14 보다 낮은 판에는 이것만 있다.
    (width as MediaQueryList).addListener?.(onCohortChange);
  }

  document.addEventListener('erp:order-saved', function () { // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
    if (frozen) {
      window.location.reload();
    }
  });
}
