/** 견적서의 회사, 손님, 결제 칸을 채운다. */
import { fmtDate, fmtMoney, setText, todayStr } from './words';

/** 도장과 로고를 고르는 값. 참 · 거짓 하나만 넘기면 라홈인지를 뜻한다. */
export type LogoOpts = boolean | { isLahom?: unknown; factory2?: unknown } | null | undefined;

type Text = string | null | undefined;

export interface CompanyInfo {
    name?: Text;
    ceo?: Text;
    business_number?: Text;
    address?: Text;
    industry?: Text;
    phone?: Text;
    customer_center?: Text;
}

export interface CustomerInfo {
    customer_name?: Text;
    customer_phone?: Text;
    site_address?: Text;
    construction_date?: Text;
    manager_name?: Text;
    manager_phone?: Text;
}

export interface FreeInputLine {
    label?: Text;
    amount?: number | string | null;
}

export interface PaymentSummary {
    shipping_price?: number | string | null;
    total_amount?: number | string | null;
    discount_amount?: number | string | null;
    free_input_lines?: (FreeInputLine | null)[] | null;
    deposit_amount?: number | null;
    balance_amount?: number | string | null;
    legal_notice?: Text;
}

export interface PayAccount {
    bank?: Text;
    account?: Text | string[];
    holder?: Text;
}

export interface PaymentInfo extends PayAccount {
    accounts?: (PayAccount | null)[] | null;
    notice?: Text;
}

function _normalizeLogoOpts(logoOpts: LogoOpts) {
    if (typeof logoOpts === 'boolean') {
        return { isLahom: logoOpts, factory2: false };
    }
    return {
        isLahom: !!(logoOpts && logoOpts.isLahom),
        factory2: !!(logoOpts && logoOpts.factory2),
    };
}

const MAIN_LOGO_CLASS = 'erp-est-logo--lahom'; // noqa: FOMS1 — 스타일 파일과 함께 쓰는 class 이름

export function applyEstimateLogo(logoOpts: LogoOpts) {
    const opts = _normalizeLogoOpts(logoOpts);
    const logoEl = document.getElementById('est-logo-img') as HTMLImageElement | null;
    if (!logoEl) {
        return;
    }
    const factory2Src = logoEl.dataset.factory2Src;
    const mainSrc = logoEl.dataset.lahomSrc; // noqa: FOMS1 — 화면 틀이 로고 주소를 적어 두는 속성 이름
    const otherSrc = logoEl.dataset.haudSrc;

    if (opts.factory2 && factory2Src) {
        logoEl.src = factory2Src;
        logoEl.classList.remove('erp-est-logo--haud');
        logoEl.classList.add(MAIN_LOGO_CLASS);
        return;
    }
    // 그림 주소는 화면 틀이 늘 적어 둔다. 빠졌을 때도 옛 코드처럼 그대로 넣는다.
    if (opts.isLahom) {
        logoEl.src = mainSrc!;
        logoEl.classList.remove('erp-est-logo--haud');
        logoEl.classList.add(MAIN_LOGO_CLASS);
        return;
    }
    logoEl.src = (otherSrc || mainSrc)!;
    logoEl.classList.remove(MAIN_LOGO_CLASS);
    logoEl.classList.add('erp-est-logo--haud');
}

export function applyEstimateStamp(logoOpts: LogoOpts) {
    const opts = _normalizeLogoOpts(logoOpts);
    const stampEl = document.getElementById('est-stamp-img') as HTMLImageElement | null;
    if (!stampEl) {
        return;
    }
    const factory2Src = stampEl.dataset.factory2Src;
    const defaultSrc = stampEl.dataset.defaultSrc || stampEl.src;

    if (opts.factory2 && factory2Src) {
        stampEl.src = factory2Src;
        stampEl.classList.add('erp-est-stamp--factory2');
    } else {
        stampEl.src = defaultSrc;
        stampEl.classList.remove('erp-est-stamp--factory2');
    }
    stampEl.classList.remove('erp-est-hidden');
}

export function applyCompanyInfo(ci: CompanyInfo, logoOpts: LogoOpts) {
    setText('est-company-name', ci.name);
    setText('est-company-ceo', ci.ceo);
    setText('est-company-biznum', ci.business_number);
    setText('est-company-address', ci.address);
    setText('est-company-industry', ci.industry);
    setText('est-company-phone', ci.phone);
    setText('est-company-center', ci.customer_center);

    applyEstimateLogo(logoOpts);
    applyEstimateStamp(logoOpts);
}

export function applyCustomerInfo(d: CustomerInfo) {
    setText('est-customer-name', d.customer_name);
    setText('est-customer-phone', d.customer_phone);
    setText('est-site-address', d.site_address);
    const today = todayStr();
    setText('est-estimate-date', fmtDate(today));
    setText('est-construction-date', fmtDate(d.construction_date));
    setText('est-manager-name', d.manager_name);
    setText('est-manager-phone', d.manager_phone);

    const phoneDigits = (d.customer_phone || '').replace(/\D/g, '');
    setText('est-estimate-number', today.replace(/-/g, '') + '_' + (phoneDigits || '미리보기'));
    setText('est-created-date', today);
}

function _renderPaymentAccounts(accountsWrap: HTMLElement, pi: PaymentInfo | null | undefined) {
    let list: (PayAccount | null)[] = [];
    if (pi && Array.isArray(pi.accounts) && pi.accounts.length > 0) {
        list = pi.accounts;
    } else if (pi && pi.bank) {
        list = [{ bank: pi.bank, account: pi.account, holder: pi.holder }];
    }
    accountsWrap.innerHTML = '';
    list.forEach(function (acc) {
        if (!acc) return;
        const block = document.createElement('div');
        block.className = 'erp-est-pay-account-block';
        const line = document.createElement('div');
        line.className = 'erp-est-bank-line';
        const bSpan = document.createElement('span');
        bSpan.className = 'fw-bold';
        bSpan.textContent = acc.bank || '';
        const sep = document.createElement('span');
        sep.className = 'erp-est-sep';
        sep.textContent = '|';
        const accSpan = document.createElement('span');
        const acct = acc.account;
        accSpan.textContent = Array.isArray(acct) ? (acct[0] || '') : (acct || '');
        line.appendChild(bSpan);
        line.appendChild(sep);
        line.appendChild(accSpan);
        const holder = document.createElement('div');
        holder.className = 'erp-est-pay-holder';
        holder.textContent = '예금주 : ' + (acc.holder || '');
        block.appendChild(line);
        block.appendChild(holder);
        accountsWrap.appendChild(block);
    });
}

function _renderFreeInputRows(lines: PaymentSummary['free_input_lines']) {
    const wrap = document.getElementById('est-free-input-rows');
    if (!wrap) return;
    wrap.innerHTML = '';
    const list = Array.isArray(lines) ? lines : [];
    list.forEach(function (row) {
        if (!row) return;
        const amount = Number(row.amount) || 0;
        if (amount <= 0) return;
        const lineEl = document.createElement('div');
        lineEl.className = 'erp-est-sum-row erp-est-sum-free-input';
        const labelEl = document.createElement('span');
        labelEl.className = 'erp-est-sum-label';
        // 배송 같은 자유 입력 금액은 출고가에 이미 들어 있다고 알려 주는 글이다. 지우지 않는다.
        labelEl.textContent = String(row.label || '추가') + ' (총견적 포함)';
        const valueEl = document.createElement('span');
        valueEl.className = 'erp-est-sum-value erp-est-sum-free-input-val';
        valueEl.textContent = fmtMoney(amount);
        lineEl.appendChild(labelEl);
        lineEl.appendChild(valueEl);
        wrap.appendChild(lineEl);
    });
}

export function applyPaymentInfo(d: PaymentSummary, pi: PaymentInfo | null | undefined) {
    // 출고가 = 품목 합 + 배송(자유 입력) - 할인. 서버가 shipping_price 로 내려 준다.
    // 이 값이 없는 옛 답은 total_amount - discount_amount 로 같은 셈을 한다.
    let shippingPrice = d.shipping_price;
    if (shippingPrice == null || shippingPrice === '') {
        shippingPrice = Math.max(0, Number(d.total_amount || 0) - Number(d.discount_amount || 0));
    }
    setText('est-total-amount', fmtMoney(shippingPrice));
    _renderFreeInputRows(d.free_input_lines);

    const depositRow = document.getElementById('est-deposit-row');
    if (d.deposit_amount && d.deposit_amount > 0) {
        setText('est-deposit-amount', fmtMoney(d.deposit_amount));
        if (depositRow) depositRow.classList.remove('erp-est-hidden');
    } else {
        if (depositRow) depositRow.classList.add('erp-est-hidden');
    }

    // 할인은 출고가에서 이미 빠졌으므로 읽기만 하는 요약에서는 할인 줄을 늘 숨긴다.
    const discountRow = document.getElementById('est-discount-row');
    if (discountRow) discountRow.classList.add('erp-est-hidden');

    setText('est-balance-amount', fmtMoney(d.balance_amount));

    const accountsWrap = document.getElementById('est-pay-accounts');
    if (accountsWrap) {
        _renderPaymentAccounts(accountsWrap, pi);
    }

    setText('est-pay-notice', pi && pi.notice);
    setText('est-legal-notice', d.legal_notice);
}

export function applyPaymentAccountsOnly(pi: PaymentInfo | null | undefined) {
    const accountsWrap = document.getElementById('est-pay-accounts');
    if (accountsWrap) {
        _renderPaymentAccounts(accountsWrap, pi);
    }
    setText('est-pay-notice', pi && pi.notice);
}
