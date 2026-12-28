/**
 * 계산기에 없어 담당자에게 넘긴 가구 목록(관리자만 — 설계서 2026-12-16-quote-missing-product-admin-add).
 * [계산기에 넣기] = 아래 '제품 추가' 칸을 비우고 이름만 채운다. 값 · 견적 규칙은 관리자가 넣고 저장한다(저장 = 관리자 확인).
 * 목록이 비거나 못 읽으면 카드를 숨긴 채 둔다.
 */
(function () {
    'use strict';

    function cell(text) {
        var td = document.createElement('td');
        td.textContent = text;
        return td;
    }

    function fillName(name) {
        var resetBtn = document.getElementById('resetFormBtn');
        if (resetBtn) resetBtn.click();
        var nameEl = document.getElementById('productName');
        var form = document.getElementById('productForm');
        if (!nameEl || !form) return;
        nameEl.value = name;
        form.scrollIntoView({ behavior: 'smooth' });
        nameEl.focus();
    }

    function row(item) {
        var tr = document.createElement('tr');
        tr.appendChild(cell(item.name));
        tr.appendChild(cell(item.count + '건'));
        tr.appendChild(cell(item.last_date || ''));
        var td = document.createElement('td');
        td.className = 'text-end';
        if (item.in_calculator) {
            var tag = document.createElement('span');
            tag.className = 'badge bg-success';
            tag.textContent = '계산기에 있음';
            td.appendChild(tag);
        } else {
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'btn btn-sm btn-primary';
            btn.textContent = '계산기에 넣기';
            btn.dataset.name = item.name;
            btn.addEventListener('click', function () { fillName(this.dataset.name); });
            td.appendChild(btn);
        }
        tr.appendChild(td);
        return tr;
    }

    async function load() {
        var card = document.getElementById('missingProductsCard');
        var body = document.getElementById('missingProductsBody');
        if (!card || !body || !card.dataset.url) return;
        try {
            var res = await fetch(card.dataset.url, { credentials: 'same-origin', headers: { 'Accept': 'application/json' } });
            var data = await res.json();
            if (!data.success || !data.data || !Array.isArray(data.data.items) || !data.data.items.length) return;
            body.replaceChildren.apply(body, data.data.items.map(row));
            card.classList.remove('d-none');
        } catch (e) {
            // 목록은 도움 칸이다 — 못 읽으면 숨긴 채 둔다.
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', load);
    } else {
        load();
    }
})();
