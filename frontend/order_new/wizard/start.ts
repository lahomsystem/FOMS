/** 주문 마법사를 켠다. */
import { offer } from '../../shell/hub';
import { bindWizardDepositInput, bindWizardPriceInputs, recalcWizardAmounts } from './amounts';
import { validateStep } from './check';
import { readValue } from './collect';
import { applyPayload, clearAlpineErrors, syncFlagFieldVisibility } from './fill';
import { buildPayload, mergeDraftPayload } from './merge';
import {
  addSpecRow,
  cloneProductCard,
  findFirstEmptyProductCard,
  refreshSpecWidthPreviews,
  renumberProductCards,
  revealEmptyProductCard,
  updateSpecDelVisibility,
  updateSpecWidthPreview,
} from './product-cards';
import { MAX_STEP, focusStepFirstField, isIosLike, setStep } from './steps';

const DEFAULT_EXIT_HREF = "/erp/dashboard";

function readWizardExitHref(root) {
  let href = root && root.getAttribute("data-exit-href");
  href = (href || "").trim();
  return href || DEFAULT_EXIT_HREF;
}

/**
 * 주문 등록(PUSH 없이 ERP 만) — "PUSH 없이 주문만 등록" 비상 버튼과 PUSH 진입점이 없을 때 쓴다.
 *
 * 예전에는 `submitOrder().then(...)` 하나뿐이라 **실패가 무음이었다**. fetch 가 거부되거나
 * (회선 끊김·iOS 백그라운드 전환) 서버가 JSON 이 아닌 응답(500 HTML·로그인 리다이렉트)을
 * 주면 `res.json()` 이 거부되는데, 잡는 자리가 없어 alert 도 상태 문구도 뜨지 않았다.
 * 사용자는 등록된 줄 알고 화면을 떠나고 주문은 없었다(2026-09-10 유실 1건).
 *
 * 그래서 세 가지를 함께 건다: 누르는 즉시 잠금 + "등록 중…" 표시, 실패 시 반드시 알림,
 * 실패 뒤 버튼 원상복구(다시 누를 수 있어야 한다). 성공은 화면을 떠나므로 복구하지 않는다.
 * @param {HTMLElement} root 마법사 루트.
 * @param {Object} draftClient 초안 클라이언트.
 * @returns {void}
 */
function submitOrderWithFeedback(root, draftClient) {
  const submitBtn = root.querySelector("#foms-wizard-next");
  if (submitBtn && submitBtn.disabled) {
    return;
  }
  const restoreLabel = submitBtn ? submitBtn.textContent : "";
  function unlock() {
    if (!submitBtn) {
      return;
    }
    submitBtn.disabled = false;
    submitBtn.textContent = restoreLabel;
  }
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = "등록 중…";
  }
  draftClient
    .submitOrder()
    .then(function (result) {
      if (result.data && result.data.success) {
        // 끝난 마법사는 방문 기록에서 뺀다 — 뒤로 가기로 빈 마법사가 다시 열려 빈 초안이 생겼다.
        window.location.replace(readWizardExitHref(root));
        return;
      }
      const msg = (result.data && result.data.error) || "주문 등록에 실패했습니다.";
      window.alert(msg);
      unlock();
    })
    .catch(function () {
      window.alert(
        "주문 등록에 실패했습니다 — 통신이 끊겼습니다.\n연결을 확인하고 아래 등록 버튼을 다시 눌러 주세요. 입력한 내용은 그대로 남아 있습니다."
      );
      unlock();
    });
}

function init() {
  const root = document.getElementById("foms-wizard-root");
  if (!root || !window.FomsDraftClient) {
    return;
  }

  let currentStep = parseInt(root.getAttribute("data-initial-step") || "1", 10);
  if (isNaN(currentStep) || currentStep < 1) {
    currentStep = 1;
  }
  if (currentStep > MAX_STEP) {
    currentStep = MAX_STEP;
  }

  const draftKey = root.getAttribute("data-draft-key") || "";

  var draftClient = new window.FomsDraftClient(root, {
    getStep: function () {
      return currentStep;
    },
    getPayload: function () {
      return buildPayload(root, currentStep);
    },
    onConflict: function (remote) {
      const dialog = root.querySelector("#foms-wizard-conflict");
      if (!dialog) return;
      dialog.classList.add("is-open");
      dialog._remote = remote;
    },
    onRecovered: function (remote) {
      const payload = remote.payload || {};
      applyPayload(root, payload, draftKey, function () {
        draftClient.scheduleSave();
      });
      if (payload.step) {
        currentStep = payload.step;
        setStep(root, currentStep);
      }
    },
  });

  window.fomsWizardDraftClient = draftClient; // 4단계 발송(wizard-send.js) 강제 flush 진입점
  draftClient.bindAutosave();
  setStep(root, currentStep);
  // 진입 즉시 1단계 첫 칸에 커서를 둔다.
  // 안드로이드 크롬은 여기서 커서가 놓인다. **아이폰 사파리는 제스처가 없으면 포커스
  // 자체를 안 준다** — 그때만 첫 탭을 빌리는 대비책을 건다(사용자 제보 2026-09-15).
  // 진입 시 첫 칸에 커서를 둔다 — **아이폰은 제외한다.**
  //
  // 사파리는 제스처 안에서 일어난 **진짜 포커스 변화**에만 자판을 올린다. 마법사 진입은
  // 새 문서를 여는 이동이라 제스처가 없어 자판이 안 뜨는데, 여기서 미리 포커스를 줘 버리면
  // 그 뒤 사용자가 그 칸을 탭해도 **포커스 변화가 없어 자판이 영영 안 올라온다.**
  // 즉 이 자동 포커스가 아이폰에서 원래 되던 동작을 망가뜨린다(2026-09-15 제보 4회).
  // 안 하면 그 칸은 2단계 제품명과 똑같이 굴러간다 — 탭 한 번에 자판이 올라온다.
  //
  // 단계 전환(setStep 직후 호출)은 버튼 탭 제스처 안이고 아직 포커스가 없던 칸이라
  // 아이폰에서도 자판이 뜬다 — 그쪽은 그대로 둔다.
  if (!isIosLike()) {
    focusStepFirstField(root, currentStep);
  }

  if (window.FomsWizardAttachments) {
    window.FomsWizardAttachments.bindAll(root, draftKey, function () {
      draftClient.scheduleSave();
    });
  }
  if (window.fomsProductItem && typeof window.fomsProductItem.initWizardProducts === "function") {
    window.fomsProductItem.initWizardProducts(root);
  }
  bindWizardDepositInput(root, function () {
    draftClient.scheduleSave();
  });
  bindWizardPriceInputs(root, function () {
    draftClient.scheduleSave();
  });
  recalcWizardAmounts(root);

  const addProductBtn = root.querySelector("#foms-wizard-add-product");
  if (addProductBtn) {
    addProductBtn.addEventListener("click", function () {
      const container = root.querySelector("#foms-wizard-products");
      if (!container) {
        return;
      }
      const addedCard = cloneProductCard(container, draftKey, function () {
        draftClient.scheduleSave();
      });
      // 사용자가 방금 만든 카드는 바로 입력할 수 있어야 한다(초안 복원 경로는 접힘 유지).
      if (addedCard) {
        revealEmptyProductCard(addedCard);
      }
      draftClient.scheduleSave();
    });
  }

  // 제품명 에러는 전역 키(errors.product_name)라 모든 카드를 함께 검사해야 한다.
  // 개별 카드 @input 즉시해제는 (1) 다른 카드가 비어도 조기 해제되어 다음 단계에서
  // 다시 뜨고 (2) 복제 카드에서 Alpine 디렉티브 바인딩이 누락될 수 있다.
  // 위임 리스너로 '모든 카드가 채워졌을 때만' 해제한다(복제 카드 포함 안정 동작).
  const productsContainer = root.querySelector("#foms-wizard-products");
  if (productsContainer) {
    productsContainer.addEventListener("input", function (e) {
      const target = e.target;
      if (target && target.matches && target.matches('[data-product-field="spec_width"]')) {
        updateSpecWidthPreview(target);
      }
      if (target && target.matches && target.matches('[data-product-field="price"]')) {
        recalcWizardAmounts(root);
      }
      if (!target || !target.matches || !target.matches('[data-product-field="product_name"]')) {
        return;
      }
      const scan = findFirstEmptyProductCard(root);
      if (scan.count && !scan.firstEmpty) {
        clearAlpineErrors(root);
      }
    });
  }

  // 주문 구분 체크 → 하위 입력 노출 동기화(+ 초안 저장).
  syncFlagFieldVisibility(root);
  ["#wiz-flag-regional", "#wiz-flag-urgent"].forEach(function (sel) {
    const el = root.querySelector(sel);
    if (!el) {
      return;
    }
    el.addEventListener("change", function () {
      syncFlagFieldVisibility(root);
      draftClient.scheduleSave();
    });
  });
  const regionalTypeEl = root.querySelector("#wiz-regional-construction-type");
  if (regionalTypeEl) {
    regionalTypeEl.addEventListener("change", function () {
      if (readValue(regionalTypeEl)) {
        clearAlpineErrors(root);
      }
      draftClient.scheduleSave();
    });
  }

  // 규격 행 추가/삭제(위임 → 동적 카드/행 대응).
  root.querySelectorAll("[data-product-index]").forEach(updateSpecDelVisibility);
  refreshSpecWidthPreviews(root);
  renumberProductCards(root.querySelector("#foms-wizard-products"));
  root.addEventListener("click", function (e) {
    const removeProductBtn = e.target.closest("[data-foms-product-remove]");
    if (removeProductBtn) {
      e.preventDefault();
      e.stopPropagation();
      const pContainer = root.querySelector("#foms-wizard-products");
      const pCard = removeProductBtn.closest("[data-product-index]");
      if (!pContainer || !pCard) {
        return;
      }
      if (pContainer.querySelectorAll("[data-product-index]").length <= 1) {
        return;
      }
      const pName = readValue(pCard.querySelector('[data-product-field="product_name"]'));
      const pLabel = pName || "제품 " + (parseInt(pCard.getAttribute("data-product-index") || "0", 10) + 1);
      if (!window.confirm(pLabel + " 항목을 삭제할까요?")) {
        return;
      }
      pCard.remove();
      renumberProductCards(pContainer);
      recalcWizardAmounts(root);
      const afterScan = findFirstEmptyProductCard(root);
      if (afterScan.count && !afterScan.firstEmpty) {
        clearAlpineErrors(root);
      }
      draftClient.scheduleSave();
      return;
    }
    const addBtn = e.target.closest("[data-spec-add]");
    if (addBtn) {
      const card = addBtn.closest("[data-product-index]");
      if (card) {
        const newRow = addSpecRow(card);
        if (newRow) {
          const f = newRow.querySelector('[data-product-field="spec_width"]');
          if (f && f.focus) f.focus();
        }
        draftClient.scheduleSave();
      }
      return;
    }
    const delBtn = e.target.closest("[data-spec-del]");
    if (delBtn) {
      const rowEl = delBtn.closest("[data-spec-row]");
      const delCard = delBtn.closest("[data-product-index]");
      if (rowEl) rowEl.remove();
      if (delCard) updateSpecDelVisibility(delCard);
      draftClient.scheduleSave();
      return;
    }
  });

  // 여기까지가 "연 그대로" 화면이다(기본값·카드 정리 끝). 이 뒤로 아무것도 안 바뀌면 떠날 때
  // 저장하지 않는다 — 빈 초안 행과 [복구] 전 덮어쓰기를 막는다(draft.js markBaseline).
  draftClient.markBaseline();

  draftClient.load().then(function (remote) {
    if (!remote || !remote.payload) {
      return;
    }
    const toast = root.querySelector("#foms-wizard-recover");
    if (!toast) return;
    if (remote.kept) toast.querySelector("span").textContent = "저장하지 못한 내용이 있습니다.";
    toast.classList.add("is-visible");
    toast._remote = remote;
  });

  const recoverBtn = root.querySelector("#foms-wizard-recover-btn");
  if (recoverBtn) {
    recoverBtn.addEventListener("click", function () {
      const toast = root.querySelector("#foms-wizard-recover");
      if (toast && toast._remote) {
        draftClient.applyRemote(toast._remote);
      }
      toast.classList.remove("is-visible");
    });
  }

  const conflict = root.querySelector("#foms-wizard-conflict");
  if (conflict) {
    conflict.addEventListener("click", function (ev) {
      const btn = ev.target.closest("[data-conflict]");
      if (!btn) return;
      const action = btn.getAttribute("data-conflict");
      const remoteRow = conflict._remote || {};
      const remotePayload = remoteRow.payload || {};
      if (action === "remote" && remoteRow) {
        draftClient.applyRemote(remoteRow);
      }
      if (action === "mine" && remoteRow.updated_at) {
        draftClient.updatedAt = remoteRow.updated_at;
        draftClient.flush();
      }
      if (action === "merge" && remotePayload) {
        const merged = mergeDraftPayload(buildPayload(root, currentStep), remotePayload);
        applyPayload(root, merged, draftKey, function () {
          draftClient.scheduleSave();
        });
        currentStep = merged.step || currentStep;
        setStep(root, currentStep);
        draftClient.updatedAt = remoteRow.updated_at || draftClient.updatedAt;
        draftClient.flush();
      }
      conflict.classList.remove("is-open");
    });
  }

  root.querySelector("#foms-wizard-prev").addEventListener("click", function () {
    if (currentStep <= 1) return;
    currentStep -= 1;
    setStep(root, currentStep);
    focusStepFirstField(root, currentStep); // 제스처 안 동기 호출(iOS 키보드 유지)
    draftClient.scheduleSave();
  });

  root.querySelector("#foms-wizard-next").addEventListener("click", function () {
    const err = validateStep(root, currentStep);
    if (err) {
      if (window.fomsShowToast) {
        window.fomsShowToast(err);
      } else {
        window.alert(err);
      }
      return;
    }
    if (currentStep >= MAX_STEP) {
      // 시트 확인 → 등록 → PUSH(wizard-send.js). PUSH 를 못 보내면(채널톡 미설정·미리보기 실패)
      // 거기서 "PUSH 없이 주문만 등록" 비상 버튼이 열린다 — 채널톡은 백업이고 정본은 ERP 주문이다.
      if (typeof window.FomsWizardRegisterWithPush === "function") {
        window.FomsWizardRegisterWithPush();
        return;
      }
      submitOrderWithFeedback(root, draftClient);
      return;
    }
    currentStep += 1;
    setStep(root, currentStep);
    focusStepFirstField(root, currentStep); // 제스처 안 동기 호출(iOS 키보드 유지)
    draftClient.scheduleSave();
  });

  root.querySelectorAll("[data-wizard-goto]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const target = parseInt(btn.getAttribute("data-wizard-goto"), 10);
      if (isNaN(target) || target < 1 || target > MAX_STEP) {
        return;
      }
      currentStep = target;
      setStep(root, currentStep);
      focusStepFirstField(root, currentStep); // 제스처 안 동기 호출(iOS 키보드 유지)
      draftClient.scheduleSave();
    });
  });

  // 비상 등록(PUSH 없이 ERP 만) — wizard-send.js 의 비상 버튼이 부른다.
  window.FomsWizardSubmitOnly = function () {
    const err = validateStep(root, MAX_STEP);
    if (err) {
      if (window.fomsShowToast) {
        window.fomsShowToast(err);
      } else {
        window.alert(err);
      }
      return;
    }
    submitOrderWithFeedback(root, draftClient);
  };

  const closeBtn = root.querySelector("#foms-wizard-close");
  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      // 발송은 끝났는데 등록을 안 한 채 나가면 주문이 통째로 없다(설계 D1 — 발송은 주문을
      // 만들지 않는다). 초안 푸시 54건 중 3건이 그렇게 유실됐으므로 여기서 한 번 잡는다.
      if (window.FomsWizardHasPendingSend && window.FomsWizardHasPendingSend()) {
        const ok = window.confirm(
          "발송은 끝났지만 주문은 아직 등록되지 않았습니다.\n지금 나가면 주문이 저장되지 않습니다. 나갈까요?"
        );
        if (!ok) {
          return;
        }
      }
      const exitHref = readWizardExitHref(root);
      draftClient.flush().finally(function () {
        window.location.href = exitHref;
      });
    });
  }
}

export function startWizard(): void {
  offer('FomsWizardMergeDraftPayload', mergeDraftPayload, { forOldScripts: true });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
}
