/** 화면을 열 때 이벤트를 걸고 처음 한 번 할 일을 한다. */
import { offer } from '../../shell/hub';
import {
  bindErpBalanceNoteControls,
  bindErpFreeInputTextField,
  erpBindAllPriceInputs,
  erpBindAmountInput,
  erpCalculateRemaining,
  erpRecalcItemsTotal,
} from './amount-fields';
import {
  erpParseDepositValue,
  erpParseDiscountValue,
  erpParseFreeInputAmountFromField,
} from './amount-text';
import { initAsReceiveModal } from './as-receive-form';
import { erpRenderAttachments } from './attachment-list';
import { erpBindBalanceMethodControls } from './balance-method';
import {
  erpBindAutosizeTextareas,
  erpGetItemRows,
  erpOpenFirstItemRow,
  erpRefreshItemRowIndices,
  erpToggleItemRow,
} from './item-rows';
import { erpLoadStructured } from './load';
import { fomsMountErpOrderSurface } from './mount';
import { erpNormalizeConstructionWorkers } from './names';
import { erpNewItemRow } from './new-item-row';
import { ERP_ORDER_ENABLED, isErpOrderDraftMode, syncErpOrderGlobalsFromDom } from './order-id';
import {
  erpRefreshSpecCalcForOrderer,
  erpSyncPartnerLoadDateVisibility,
  erpSyncRegionalConstructionTypeVisibility,
  syncWorkflowStageByOrderer,
  toggleOrdererUI,
} from './orderer';
import { erpRefreshDepositCoinVisual } from './payment-marks';
import { erpTogglePayment } from './payment-toggle';
import { erpSaveStructured } from './save';
import { initErpMobileSecNav } from './sections';
import {
  erpBindReceivedTimeControl,
  erpBindScheduleTimeControl,
  erpBindUrgentReasonControl,
  fillErpDateTime,
} from './times';
import { bindAddressSearch } from './address-search';
import { offerOrderEditNames } from './global-names';
import { bindPhoneFormat } from './phone-format';

export function startErpOrderShared(): void {
  offerOrderEditNames();

  document.addEventListener('DOMContentLoaded', function () {
      if (typeof syncErpOrderGlobalsFromDom === 'function') {
          syncErpOrderGlobalsFromDom();
      }
      if (!ERP_ORDER_ENABLED) return;
      erpBindReceivedTimeControl();
      erpBindScheduleTimeControl('erp-measurement-time-select', 'erp-measurement-time');
      erpBindScheduleTimeControl('erp-construction-time-select', 'erp-construction-time');
      erpBindUrgentReasonControl();
      erpBindAutosizeTextareas(document);

      offer('erpTogglePayment', erpTogglePayment, { forOldScripts: true });

      // ERP Order: 발주사 드롭다운 + 직접입력 토글
      document.getElementById('erp-orderer-direct')?.addEventListener('change', function () {
          toggleOrdererUI();
          syncWorkflowStageByOrderer();
      });
      toggleOrdererUI();
      document.getElementById('erp-orderer-select')?.addEventListener('change', syncWorkflowStageByOrderer);
      document.getElementById('erp-orderer')?.addEventListener('input', syncWorkflowStageByOrderer);
      document.getElementById('erp-orderer')?.addEventListener('change', syncWorkflowStageByOrderer);
      if (isErpOrderDraftMode()) {
          syncWorkflowStageByOrderer();
      } else {
          // 저장된 주문은 여기 오기 전에 서버 단계로 이미 채워졌을 수 있다. 단계는 건드리지 않고
          // 발주사에 딸린 규격 셈 · 예약금 그림만 맞춘다.
          erpRefreshSpecCalcForOrderer();
          erpRefreshDepositCoinVisual();
      }

      // ORDER-FLAG-01: 라홈시스템·지방주문은 견적 공급자·지방 대시보드 모집단을 가르는 값이라
      // 켤 때와 끌 때 모두 확인한다. document 캡처에 두는 이유는 순서다 — 자동저장(pane 캡처)과
      // 아래 change 핸들러보다 먼저 잡아야 '취소'가 값 변경으로 새어나가지 않는다.
      if (!window.__fomsOrderFlagConfirmBound) {
          window.__fomsOrderFlagConfirmBound = true;
          const ORDER_FLAG_CONFIRM_LABELS = {
              'erp-factory2': '라홈시스템',
              'erp-regional-order': '지방주문',
          };
          document.addEventListener('change', function (event) {
              const target = event.target;
              if (!target || target.type !== 'checkbox') return;
              const label = ORDER_FLAG_CONFIRM_LABELS[target.id];
              if (!label) return;
              const nextChecked = !!target.checked;
              const question = nextChecked
                  ? `'${label}'을(를) 켤까요?`
                  : `'${label}'을(를) 끌까요?`;
              if (window.confirm(question)) return;
              // 취소: 체크 상태를 되돌리고 이벤트를 여기서 끊는다. 되돌린 상태가 곧 원래
              // 상태이므로 아래 동기화 핸들러들을 굳이 태울 필요가 없다.
              target.checked = !nextChecked;
              event.stopPropagation();
          }, true);
      }

      document.getElementById('erp-factory2')?.addEventListener('change', function () {
          if (typeof window.erpInvalidateEstimateCache === 'function') {
              window.erpInvalidateEstimateCache();
          }
          if (typeof window.erpApplyEstimateFactory2Variant === 'function') {
              window.erpApplyEstimateFactory2Variant(!!this.checked);
          }
      });

      // ERP Order: 지방주문이면 대시보드 필터용 하우드/협력사 구분을 반드시 받는다.
      document.getElementById('erp-regional-order')?.addEventListener('change', function () {
          erpSyncRegionalConstructionTypeVisibility({ clear: !this.checked });
          // 지방주문을 켜면 담당자를 양산지사로 지정할지 묻는다(아니오면 비워 둔다).
          const managerEl = document.getElementById('erp-manager');
          if (this.checked && managerEl &&
                  erpNormalizeConstructionWorkers(managerEl.value).indexOf('양산지사') === -1) {
              managerEl.value = window.confirm('담당자를 양산지사로 지정할까요?') ? '양산지사' : '';
              managerEl.dispatchEvent(new Event('input', { bubbles: true }));
              managerEl.dispatchEvent(new Event('change', { bubbles: true }));
          }
      });
      erpSyncRegionalConstructionTypeVisibility({ clear: false });

      // 지방주문 구분을 '협력사'로 고르면 시공 담당자에 양산지사를 넣는다(이미 있으면 그대로).
      document.getElementById('erp-regional-construction-type')?.addEventListener('change', function () {
          erpSyncPartnerLoadDateVisibility();
          if (this.value !== '협력사 시공') return;
          const workersEl = document.getElementById('erp-construction-workers');
          if (!workersEl || workersEl.readOnly) return; // 품목마다 나눈 주문은 칸이 잠겨 있다(출고표에서 고친다)
          const names = erpNormalizeConstructionWorkers(workersEl.value);
          if (names.indexOf('양산지사') !== -1) return;
          const current = (workersEl.value || '').trim();
          workersEl.value = current ? `${current}\n양산지사` : '양산지사';
          workersEl.dispatchEvent(new Event('input', { bubbles: true }));
          workersEl.dispatchEvent(new Event('change', { bubbles: true }));
      });

      bindAddressSearch();
      bindPhoneFormat();

      // 기본 항목 1개
      const itemsWrap = document.getElementById('erp-items');
      if (itemsWrap && itemsWrap.children.length === 0) {
          itemsWrap.appendChild(erpNewItemRow({}));
          erpRefreshItemRowIndices();
          erpOpenFirstItemRow();
          erpRecalcItemsTotal();
      }
      window.ErpItemsMasterDetail?.init?.();

      document.getElementById('erp-add-item-btn')?.addEventListener('click', function () {
          const wrap = document.getElementById('erp-items');
          if (!wrap) return;
          const newRow = erpNewItemRow({});
          wrap.appendChild(newRow);
          erpRefreshItemRowIndices();
          if (window.ErpItemsMasterDetail?.isActive?.()) {
              window.ErpItemsMasterDetail.selectItem(erpGetItemRows().length - 1);
          } else {
              erpToggleItemRow(newRow, true);
              newRow.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
          }
          erpRecalcItemsTotal();
          if (typeof erpRenderAttachments === 'function') {
              erpRenderAttachments();
          }
      });
      // 저장 버튼은 포커스를 뺏지 않는다(마우스 pointerdown 기본동작 차단).
      // 텍스트 입력(한글 IME)에 포커스를 둔 채 아래로 스크롤해 저장을 누르면
      // mousedown→blur→IME 커밋이 화면 밖 입력칸으로 네이티브 캐럿 스크롤을
      // 일으키고(부트스트랩 :root smooth 로 애니메이션), 버튼이 커서 밑에서
      // 이동해 click 이 무산되던 사고("저장 누르면 스크롤만 올라가고 저장 안 됨,
      // 재클릭은 됨")의 근본 수정. 터치는 제외 — pointerdown preventDefault 가
      // 모바일에서 click 합성을 막을 수 있다.
      document.getElementById('erp-save-btn')?.addEventListener('pointerdown', function (e) {
          if (e.pointerType === 'mouse') e.preventDefault();
      });
      document.getElementById('erp-save-btn')?.addEventListener('click', erpSaveStructured);
      document.getElementById('erp-load-btn')?.addEventListener('click', () => erpLoadStructured());

      // 모바일 섹션 이동 칩: 탭하면 해당 섹션으로 스크롤 + 접힌 섹션 펼침.
      // fragment 재실행 대비 singleton guard(중복 바인딩 차단).
      (initErpMobileSecNav)();

      // AS 접수 모달: 파일 미리보기, 10MB 경고, 제출, 취소 시 롤백
      (initAsReceiveModal)();
      erpBindAmountInput(
          document.querySelector<HTMLInputElement>('#erp-deposit-amount'),
          erpParseDepositValue,
          function () {
              erpCalculateRemaining();
              if (typeof erpRefreshDepositCoinVisual === 'function') {
                  erpRefreshDepositCoinVisual();
              }
          }
      );
      erpBindAmountInput(document.querySelector<HTMLInputElement>('#erp-discount-amount'), erpParseDiscountValue);
      erpBindAmountInput(document.querySelector<HTMLInputElement>('#erp-free-input-amount'), erpParseFreeInputAmountFromField);
      erpBindAllPriceInputs(document.getElementById('erp-items'));

      (bindErpFreeInputTextField)();

      erpBindBalanceMethodControls();

      (bindErpBalanceNoteControls)();

      // 초기 structured/첨부 로드는 fomsMountErpOrderSurface가 담당한다.
      // (여기서 erpLoadStructured를 또 호출하면 edit 화면에서 이중 fetch·DOM 주입이 발생해
      // 모바일 크롬이 STATUS_BREAKPOINT로 다운될 수 있다.)
      if (isErpOrderDraftMode()) {
          // 1. 처음 로드 시 시도
          fillErpDateTime();

          // 2. 탭 전환 시 시도
          const erpTabBtn = document.getElementById('erp-order-tab');
          if (erpTabBtn) {
              erpTabBtn.addEventListener('shown.bs.tab', fillErpDateTime);
          }
      }
  });

  if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fomsMountErpOrderSurface);
  } else {
      fomsMountErpOrderSurface();
  }
  if (!window.__erpOrderMainContentSwapListenerBound) {
      window.__erpOrderMainContentSwapListenerBound = true;
      document.addEventListener("foms:main-content-swapped", function () {
          if (typeof window.fomsMountErpOrderSurface === "function") {
              window.fomsMountErpOrderSurface();
          }
      });
  }
}
