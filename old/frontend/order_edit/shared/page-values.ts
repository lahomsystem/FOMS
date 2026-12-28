/** 서버가 화면에 적어 둔 값을 주문서와 옛 스크립트가 찾을 수 있게 내놓는다. */
import { offer } from '../../shell/hub';
import type { PaymentIcons } from './types';

const forOldScripts = { forOldScripts: true };

/** 값을 적어 두지 않은 화면은 스스로 내놓은 값이 있으니 건드리지 않는다. */
export function startPageValues(): void {
  const page = document.getElementById('erp-order-config')?.dataset;
  if (page?.myRole === undefined) return;
  const icons: PaymentIcons = {
    depositConfirmed: page.payIconDepositConfirmed,
    depositUnconfirmed: page.payIconDepositUnconfirmed,
    balanceConfirmed: page.payIconBalanceConfirmed,
    balanceUnconfirmed: page.payIconBalanceUnconfirmed,
  };
  offer('__ERP_PAYMENT_ICON_URLS', icons, forOldScripts);
  offer('ERP_SPEC_PICKER_ENABLED', page.specPickerEnabled === 'true', forOldScripts);
  offer('MY_ROLE', page.myRole, forOldScripts);
}
