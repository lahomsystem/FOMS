/** 아직 옛 이름으로 부르는 스크립트와 단추가 찾을 수 있게 주문서 함수를 내놓는다. */
import { offer } from '../../shell/hub';
import {
  erpBindAllPriceInputs,
  erpBindAmountInput,
  erpBindPriceInput,
  erpCalculateRemaining,
  erpSumItemsSubtotal,
  erpToggleBalanceNoteSection,
} from './amount-fields';
import {
  erpBuildFreeInputStoredValue,
  erpFormatDepositDisplay,
  erpFormatFreeInputForConversion,
  erpFormatMoneyKRW,
  erpParseDepositValue,
  erpParseDiscountValue,
  erpParseFreeInputAmountFromField,
  erpParseFreeInputLabelText,
  erpParseFreeInputText,
  erpSplitFreeInputForForm,
} from './amount-text';
import {
  erpBuildTotals,
  erpCoerceAmount,
  erpParseFreeInputAmount,
  erpResolveBalanceNote,
  erpResolveCashReceipt,
  erpResolveDepositAmount,
  erpResolveDiscountAmount,
  erpResolveFreeInputText,
  erpSumFreeInputAmountFromText,
} from './amounts';
import { erpAppendAsReceiveFiles } from './as-receive-files';
import { erpOpenAttachmentPreview } from './attachment-preview';
import { erpDeleteAttachment } from './attachment-upload';
import { erpLinkAttachmentToItem } from './attachments';
import {
  erpBalanceConfirmedSuffix,
  erpBindBalanceMethodControls,
  erpRenderBalanceMethodUI,
  erpSaveBalanceMethod,
} from './balance-method';
import { ERP_PRESERVED_TOP_LEVEL_KEYS, erpCollectStructured } from './collect';
import { erpFillOrderForm } from './fill';
import { erpUploadItemAttachmentsPromptless } from './item-attachments';
import { erpBindAutosizeTextareas } from './item-rows';
import { erpLoadStructured } from './load';
import {
  closeMeasurementDayModal,
  loadMeasurementPanel,
  openMeasurementDayModal,
  renderMeasurementSchedulerCountBadges,
} from './measure-days';
import { _erpIsBalancePaymentConfirmed } from './message-parts';
import { _erpMarkSurfaceReady, fomsMountErpOrderSurface } from './mount';
import {
  erpFormatConstructionWorkers,
  erpJoinSiteAddress,
  erpManagerNamesFromSd,
  erpNormalizeConstructionWorkers,
  erpSplitNamesOutsideParens,
} from './names';
import { erpSetStatus, erpToastVisibleHere } from './notice';
import {
  ERP_ORDER_ENABLED,
  erpCanUsePersistedOrderAction,
  erpEnsureDraftOrderId,
  erpFollowRecordVersion,
  erpGetDraftEndpoint,
  erpGetDraftRequestToken,
  erpIsDraftBackedOrder,
  erpRequireOrderIdOrWarn,
  erpResolveCurrentOrderId,
  erpSetDraftBanner,
  erpSetOrderId,
  isErpOrderDraftMode,
  offerOrderId,
  syncErpOrderGlobalsFromDom,
} from './order-id';
import {
  adjustTextareaHeight,
  erpApplyAsStageDisplay,
  erpGetRegionalConstructionType,
  erpRefreshSpecCalcForOrderer,
  getOrdererValue,
  syncWorkflowStageByMeasurementDate,
  syncWorkflowStageByOrderer,
  toggleOrdererUI,
} from './orderer';
import {
  ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS,
  _erpNormalizePaymentData,
  _erpPaymentIconSrc,
  _erpRefreshDepositCoinVisual,
  _erpShouldShowLahomDepositGold,
  _erpUpdatePaymentConfirmUI,
} from './payment-marks';
import { erpToggleLocalPaymentState } from './payment-toggle';
import { erpAppendFocusOrderParam, erpCarryLocalOnlyKeys, erpSaveStructured } from './save';
import { erpReadScheduleTimeValue } from './times';
import { _erpBoolConfirmed, escapeHtml, formatPhoneAuto } from './words';

export function offerOrderEditNames(): void {
  offerOrderId();
  offer('_erpBoolConfirmed', _erpBoolConfirmed, { forOldScripts: true });
  offer('ERP_ORDER_ENABLED', ERP_ORDER_ENABLED, { forOldScripts: true });
  offer('_erpPaymentIconSrc', _erpPaymentIconSrc, { forOldScripts: true });
  offer('ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS', ERP_LAHOM_STANDARD_DEPOSIT_AMOUNTS, { forOldScripts: true });
  offer('_erpShouldShowLahomDepositGold', _erpShouldShowLahomDepositGold, { forOldScripts: true });
  offer('erpCoerceAmount', erpCoerceAmount, { forOldScripts: true });
  offer('erpResolveDepositAmount', erpResolveDepositAmount, { forOldScripts: true });
  offer('erpResolveDiscountAmount', erpResolveDiscountAmount, { forOldScripts: true });
  offer('erpResolveCashReceipt', erpResolveCashReceipt, { forOldScripts: true });
  offer('erpResolveBalanceNote', erpResolveBalanceNote, { forOldScripts: true });
  offer('erpResolveFreeInputText', erpResolveFreeInputText, { forOldScripts: true });
  offer('erpSumFreeInputAmountFromText', erpSumFreeInputAmountFromText, { forOldScripts: true });
  offer('erpParseFreeInputAmount', erpParseFreeInputAmount, { forOldScripts: true });
  offer('erpBuildTotals', erpBuildTotals, { forOldScripts: true });
  offer('_erpNormalizePaymentData', _erpNormalizePaymentData, { forOldScripts: true });
  offer('_erpUpdatePaymentConfirmUI', _erpUpdatePaymentConfirmUI, { forOldScripts: true });
  offer('_erpRefreshDepositCoinVisual', _erpRefreshDepositCoinVisual, { forOldScripts: true });
  offer('escapeHtml', escapeHtml, { forOldScripts: true });
  offer('formatPhoneAuto', formatPhoneAuto, { forOldScripts: true });
  offer('getOrdererValue', getOrdererValue, { forOldScripts: true });
  offer('erpSplitNamesOutsideParens', erpSplitNamesOutsideParens, { forOldScripts: true });
  offer('erpNormalizeConstructionWorkers', erpNormalizeConstructionWorkers, { forOldScripts: true });
  offer('erpFormatConstructionWorkers', erpFormatConstructionWorkers, { forOldScripts: true });
  offer('erpJoinSiteAddress', erpJoinSiteAddress, { forOldScripts: true });
  offer('erpManagerNamesFromSd', erpManagerNamesFromSd, { forOldScripts: true });
  offer('toggleOrdererUI', toggleOrdererUI, { forOldScripts: true });
  offer('erpRefreshSpecCalcForOrderer', erpRefreshSpecCalcForOrderer, { forOldScripts: true });
  offer('syncWorkflowStageByOrderer', syncWorkflowStageByOrderer, { forOldScripts: true });
  offer('erpApplyAsStageDisplay', erpApplyAsStageDisplay, { forOldScripts: true });
  offer('erpFollowRecordVersion', erpFollowRecordVersion, { forOldScripts: true });
  offer('syncWorkflowStageByMeasurementDate', syncWorkflowStageByMeasurementDate, { forOldScripts: true });
  offer('adjustTextareaHeight', adjustTextareaHeight, { forOldScripts: true });
  offer('erpGetDraftEndpoint', erpGetDraftEndpoint, { forOldScripts: true });
  offer('erpGetDraftRequestToken', erpGetDraftRequestToken, { forOldScripts: true });
  offer('erpSetDraftBanner', erpSetDraftBanner, { forOldScripts: true });
  offer('erpSetOrderId', erpSetOrderId, { forOldScripts: true });
  offer('erpEnsureDraftOrderId', erpEnsureDraftOrderId, { forOldScripts: true });
  offer('erpRequireOrderIdOrWarn', erpRequireOrderIdOrWarn, { forOldScripts: true });
  offer('erpResolveCurrentOrderId', erpResolveCurrentOrderId, { forOldScripts: true });
  offer('erpIsDraftBackedOrder', erpIsDraftBackedOrder, { forOldScripts: true });
  offer('erpCanUsePersistedOrderAction', erpCanUsePersistedOrderAction, { forOldScripts: true });
  offer('erpToggleLocalPaymentState', erpToggleLocalPaymentState, { forOldScripts: true });
  offer('erpBalanceConfirmedSuffix', erpBalanceConfirmedSuffix, { forOldScripts: true });
  offer('erpRenderBalanceMethodUI', erpRenderBalanceMethodUI, { forOldScripts: true });
  offer('erpSaveBalanceMethod', erpSaveBalanceMethod, { forOldScripts: true });
  offer('erpBindBalanceMethodControls', erpBindBalanceMethodControls, { forOldScripts: true });
  offer('erpSetStatus', erpSetStatus, { forOldScripts: true });
  offer('erpCarryLocalOnlyKeys', erpCarryLocalOnlyKeys, { forOldScripts: true });
  offer('erpToastVisibleHere', erpToastVisibleHere, { forOldScripts: true });
  offer('erpFormatMoneyKRW', erpFormatMoneyKRW, { forOldScripts: true });
  offer('erpParseDepositValue', erpParseDepositValue, { forOldScripts: true });
  offer('erpParseDiscountValue', erpParseDiscountValue, { forOldScripts: true });
  offer('erpParseFreeInputLabelText', erpParseFreeInputLabelText, { forOldScripts: true });
  offer('erpParseFreeInputAmountFromField', erpParseFreeInputAmountFromField, { forOldScripts: true });
  offer('erpSplitFreeInputForForm', erpSplitFreeInputForForm, { forOldScripts: true });
  offer('erpBuildFreeInputStoredValue', erpBuildFreeInputStoredValue, { forOldScripts: true });
  offer('erpFormatFreeInputForConversion', erpFormatFreeInputForConversion, { forOldScripts: true });
  offer('erpParseFreeInputText', erpParseFreeInputText, { forOldScripts: true });
  offer('erpFormatDepositDisplay', erpFormatDepositDisplay, { forOldScripts: true });
  offer('erpBindAmountInput', erpBindAmountInput, { forOldScripts: true });
  offer('erpSumItemsSubtotal', erpSumItemsSubtotal, { forOldScripts: true });
  offer('erpToggleBalanceNoteSection', erpToggleBalanceNoteSection, { forOldScripts: true });
  offer('erpBindPriceInput', erpBindPriceInput, { forOldScripts: true });
  offer('erpBindAllPriceInputs', erpBindAllPriceInputs, { forOldScripts: true });
  offer('erpFillOrderForm', erpFillOrderForm, { forOldScripts: true });
  offer('ERP_PRESERVED_TOP_LEVEL_KEYS', ERP_PRESERVED_TOP_LEVEL_KEYS, { forOldScripts: true });
  offer('erpAppendAsReceiveFiles', erpAppendAsReceiveFiles, { forOldScripts: true });
  offer('_erpIsBalancePaymentConfirmed', _erpIsBalancePaymentConfirmed, { forOldScripts: true });
  offer('renderMeasurementSchedulerCountBadges', renderMeasurementSchedulerCountBadges, { forOldScripts: true });
  offer('closeMeasurementDayModal', closeMeasurementDayModal, { forOldScripts: true });
  offer('openMeasurementDayModal', openMeasurementDayModal, { forOldScripts: true });
  offer('loadMeasurementPanel', loadMeasurementPanel, { forOldScripts: true });
  offer('isErpOrderDraftMode', isErpOrderDraftMode, { forOldScripts: true });
  offer('syncErpOrderGlobalsFromDom', syncErpOrderGlobalsFromDom, { forOldScripts: true });
  offer('fomsErpSyncEditGlobalsFromDom', syncErpOrderGlobalsFromDom, { forOldScripts: true });
  offer('_fomsMarkErpSurfaceReady', _erpMarkSurfaceReady, { forOldScripts: true });
  offer('fomsMountErpOrderSurface', fomsMountErpOrderSurface, { forOldScripts: true });
  offer('fomsErpBootstrapErpBetaSurface', fomsMountErpOrderSurface, { forOldScripts: true });
  offer('erpSaveStructured', erpSaveStructured, { forOldScripts: true });
  offer('erpCalculateRemaining', erpCalculateRemaining, { forOldScripts: true });
  offer('erpOpenAttachmentPreview', erpOpenAttachmentPreview, { forOldScripts: true });
  offer('erpDeleteAttachment', erpDeleteAttachment, { forOldScripts: true });
  offer('erpLinkAttachmentToItem', erpLinkAttachmentToItem, { forOldScripts: true });
  offer('erpCollectStructured', erpCollectStructured, { forOldScripts: true });
  offer('erpUploadItemAttachmentsPromptless', erpUploadItemAttachmentsPromptless, { forOldScripts: true });
  offer('erpBindAutosizeTextareas', erpBindAutosizeTextareas, { forOldScripts: true });
  offer('erpLoadStructured', erpLoadStructured, { forOldScripts: true });
  offer('erpGetRegionalConstructionType', erpGetRegionalConstructionType, { forOldScripts: true });
  offer('erpAppendFocusOrderParam', erpAppendFocusOrderParam, { forOldScripts: true });
  offer('erpReadScheduleTimeValue', erpReadScheduleTimeValue, { forOldScripts: true });
}
