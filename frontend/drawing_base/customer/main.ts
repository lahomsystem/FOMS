/** 고객에게 도면 보내기 · 고객 확인 · 수정 요청 고치기 · 긴급 호출 창. 문서마다 한 번만 돈다. */
import { startOk } from './ok';
import { startOkScope } from './ok-scope';
import { startRevisionEdit } from './revision-edit';
import { startSelfSms } from './send-self-sms';
import { startSend } from './send';
import { startSignal } from './signal';
import { startUrgentCall } from './urgent-call-pc';

startSignal();
startSend();
startSelfSms();
startOkScope();
startOk();
startRevisionEdit();
startUrgentCall();
