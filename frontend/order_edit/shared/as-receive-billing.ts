/** AS 접수 창의 무상 · 유상 고르기를 맡는다. */
import { erpAsReceiveCanReseedBilling } from './as-receive';

export interface BillingParts {
    amountWrap: HTMLElement | null;
    amount: HTMLInputElement | null;
    lockedNote: HTMLElement | null;
}

const billingRadios = () =>
    Array.from(document.querySelectorAll<HTMLInputElement>('input[name="as-receive-billing"]'));

export function selectedBillingType(): string {
    return billingRadios().find((r) => r.checked)?.value ?? 'free';
}

/** 금액 칸은 유상일 때만 보인다. */
export function syncBillingUi({ amountWrap }: BillingParts): void {
    amountWrap?.classList.toggle('d-none', selectedBillingType() !== 'paid');
}

/**
 * 아무것도 골라져 있지 않으면 무상을 고른다.
 * PC 와 휴대폰 화면을 함께 그린 뒤 한쪽을 지우는 화면에서는 이름이 같은 칸끼리 선택을 빼앗겨 빈 채로 남는다.
 */
function ensureBillingSelection(): void {
    const radios = billingRadios();
    if (radios.some((r) => r.checked)) return;
    const first = radios.find((r) => r.value === 'free') || radios[0];
    if (first) first.checked = true;
}

export function startBilling(parts: BillingParts): void {
    billingRadios().forEach((r) => r.addEventListener('change', () => syncBillingUi(parts)));
    ensureBillingSelection();
}

/**
 * 이미 비용이 정해진 AS 는 그 값을 보여 주고 잠근다. 서버가 새로 고른 값을 받지 않기 때문이다.
 * 끝난 뒤 다시 접수할 때는 서버가 받으므로 연다.
 */
export function applyExistingBillingLock({ amount, lockedNote }: BillingParts): void {
    const existing = window.__erpLastStructuredData?.shipment?.as_billing;
    const kept = existing && typeof existing === 'object' && !Array.isArray(existing)
        && !erpAsReceiveCanReseedBilling() ? existing : null;
    const type = String(kept?.type || 'free');
    billingRadios().forEach((r) => {
        if (kept) r.checked = (r.value === type);
        r.disabled = !!kept;
    });
    if (amount) {
        if (kept) amount.value = String(kept.amount ?? '');
        amount.disabled = !!kept;
    }
    lockedNote?.classList.toggle('d-none', !kept);
}
