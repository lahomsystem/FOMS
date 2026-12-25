/** 연락처 칸에 하이픈을 넣는다. */
import { formatPhoneAuto } from './words';

export function bindPhoneFormat(): void {
  // ERP Order: 연락처 자동 포맷 처리
  const erpManualPhone = document.getElementById('erp-manual-phone-input');
  const erpPhoneInput = document.getElementById('erp-customer-phone');
  function applyErpPhoneFormat() {
      if (!erpPhoneInput) return;
      if (erpManualPhone && erpManualPhone.checked) return;
      const raw = erpPhoneInput.value || '';
      if (/\n/.test(raw)) return;
      erpPhoneInput.value = formatPhoneAuto(raw);
  }
  if (erpPhoneInput) {
      erpPhoneInput.addEventListener('input', applyErpPhoneFormat);
      erpPhoneInput.addEventListener('blur', applyErpPhoneFormat);
      erpPhoneInput.addEventListener('change', applyErpPhoneFormat);
  }
  if (erpManualPhone) {
      erpManualPhone.addEventListener('change', function () {
          if (!this.checked) applyErpPhoneFormat();
      });
  }
}
