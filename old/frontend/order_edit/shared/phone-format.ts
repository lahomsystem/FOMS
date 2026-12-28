/** 연락처 칸에 하이픈을 넣는다. */
import { formatPhoneAuto } from './words';

/** '직접 입력'을 켰거나 여러 줄로 적은 연락처는 적은 그대로 둔다. */
export function bindPhoneFormat(): void {
    const byHand = document.querySelector<HTMLInputElement>('#erp-manual-phone-input');
    const phone = document.querySelector<HTMLInputElement>('#erp-customer-phone');
    if (!phone) return;
    const applyErpPhoneFormat = (): void => {
        if (byHand?.checked) return;
        const raw = phone.value || '';
        if (/\n/.test(raw)) return;
        phone.value = formatPhoneAuto(raw);
    };
    for (const event of ['input', 'blur', 'change']) phone.addEventListener(event, applyErpPhoneFormat);
    byHand?.addEventListener('change', applyErpPhoneFormat);
}
