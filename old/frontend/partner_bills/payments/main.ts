/** 협력사 입금 장부 화면을 시작한다. */
import { startOnce } from '../lib/start';
import { startLedger } from './ledger';

startOnce('[data-pay-root]', startLedger, 'payReady');
