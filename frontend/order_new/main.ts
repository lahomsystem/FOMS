/** 휴대폰 새 주문 마법사의 시작 파일. 초안 저장이 없으면 마법사가 열리지 않으니 초안이 꼭 먼저다. */
import { startDraftClient } from './draft/client';
import { startDraftDevice } from './draft/device';
import { startWizardAttachments } from './send/attachments';
import { startWizardEnrich } from './send/enrich';
import { startWizardSameCustomer } from './send/same-customer';
import { startWizardSend } from './send/send';
import { startWizard } from './wizard/start';

startDraftClient();
startDraftDevice();
startWizardAttachments();
startWizardEnrich();
startWizard();
startWizardSend();
startWizardSameCustomer();
