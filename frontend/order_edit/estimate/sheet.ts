/** 견적서의 회사, 손님, 결제 칸을 채운다. */
import { _fmtDate, _fmtMoney, _setText, _todayStr } from './words';

function _normalizeLogoOpts(logoOpts) {
    if (typeof logoOpts === 'boolean') {
        return { isLahom: logoOpts, factory2: false };
    }
    return {
        isLahom: !!(logoOpts && logoOpts.isLahom),
        factory2: !!(logoOpts && logoOpts.factory2),
    };
}

export function _applyEstimateLogo(logoOpts) {
    const opts = _normalizeLogoOpts(logoOpts);
    const logoEl = document.getElementById('est-logo-img');
    if (!logoEl) {
        return;
    }
    const factory2Src = logoEl.dataset.factory2Src;
    const lahomSrc = logoEl.dataset.lahomSrc;
    const haudSrc = logoEl.dataset.haudSrc;

    if (opts.factory2 && factory2Src) {
        logoEl.src = factory2Src;
        logoEl.classList.remove('erp-est-logo--haud');
        logoEl.classList.add('erp-est-logo--lahom');
        return;
    }
    if (opts.isLahom) {
        logoEl.src = lahomSrc;
        logoEl.classList.remove('erp-est-logo--haud');
        logoEl.classList.add('erp-est-logo--lahom');
        return;
    }
    logoEl.src = haudSrc || lahomSrc;
    logoEl.classList.remove('erp-est-logo--lahom');
    logoEl.classList.add('erp-est-logo--haud');
}

export function _applyEstimateStamp(logoOpts) {
    const opts = _normalizeLogoOpts(logoOpts);
    const stampEl = document.getElementById('est-stamp-img');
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

export function _applyCompanyInfo(ci, logoOpts) {
    _setText('est-company-name', ci.name);
    _setText('est-company-ceo', ci.ceo);
    _setText('est-company-biznum', ci.business_number);
    _setText('est-company-address', ci.address);
    _setText('est-company-industry', ci.industry);
    _setText('est-company-phone', ci.phone);
    _setText('est-company-center', ci.customer_center);

    _applyEstimateLogo(logoOpts);
    _applyEstimateStamp(logoOpts);
}

export function _applyCustomerInfo(d) {
    _setText('est-customer-name', d.customer_name);
    _setText('est-customer-phone', d.customer_phone);
    _setText('est-site-address', d.site_address);
    const today = _todayStr();
    _setText('est-estimate-date', _fmtDate(today));
    _setText('est-construction-date', _fmtDate(d.construction_date));
    _setText('est-manager-name', d.manager_name);
    _setText('est-manager-phone', d.manager_phone);

    const phoneDigits = (d.customer_phone || '').replace(/\D/g, '');
    _setText('est-estimate-number', today.replace(/-/g, '') + '_' + (phoneDigits || '미리보기'));
    _setText('est-created-date', today);
}

/** @param {HTMLElement} accountsWrap */
function _renderPaymentAccounts(accountsWrap, pi) {
    let list = [];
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

function _renderFreeInputRows(lines) {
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
        // 배송 등 자유입력은 출고가에 이미 포함됨을 명시(정보성 표기, 삭제 금지).
        labelEl.textContent = String(row.label || '추가') + ' (총견적 포함)';
        const valueEl = document.createElement('span');
        valueEl.className = 'erp-est-sum-value erp-est-sum-free-input-val';
        valueEl.textContent = _fmtMoney(amount);
        lineEl.appendChild(labelEl);
        lineEl.appendChild(valueEl);
        wrap.appendChild(lineEl);
    });
}

export function _applyPaymentInfo(d, pi) {
    // 출고가(grand total) = 품목합 + 배송(자유입력) - 할인. 서버가 shipping_price로 내려준다.
    // 구버전 payload 폴백: total_amount - discount_amount (동일 공식).
    let shippingPrice = d.shipping_price;
    if (shippingPrice == null || shippingPrice === '') {
        shippingPrice = Math.max(0, Number(d.total_amount || 0) - Number(d.discount_amount || 0));
    }
    _setText('est-total-amount', _fmtMoney(shippingPrice));
    _renderFreeInputRows(d.free_input_lines);

    const depositRow = document.getElementById('est-deposit-row');
    if (d.deposit_amount && d.deposit_amount > 0) {
        _setText('est-deposit-amount', _fmtMoney(d.deposit_amount));
        if (depositRow) depositRow.classList.remove('erp-est-hidden');
    } else {
        if (depositRow) depositRow.classList.add('erp-est-hidden');
    }

    // 할인은 출고가에 이미 흡수됨 → 읽기전용 요약에서는 항상 숨긴다(별도 라인 없음).
    const discountRow = document.getElementById('est-discount-row');
    if (discountRow) discountRow.classList.add('erp-est-hidden');

    _setText('est-balance-amount', _fmtMoney(d.balance_amount));

    const accountsWrap = document.getElementById('est-pay-accounts');
    if (accountsWrap) {
        _renderPaymentAccounts(accountsWrap, pi);
    }

    _setText('est-pay-notice', pi && pi.notice);
    _setText('est-legal-notice', d.legal_notice);
}

export function _applyPaymentAccountsOnly(pi) {
    const accountsWrap = document.getElementById('est-pay-accounts');
    if (accountsWrap) {
        _renderPaymentAccounts(accountsWrap, pi);
    }
    _setText('est-pay-notice', pi && pi.notice);
}
