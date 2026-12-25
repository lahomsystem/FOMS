/** 상차 그림에 넣을 줄을 화면에서 읽어 지역 차례로 세운다. */

// 지역(시/도) 그룹 정렬용. 주소 첫 토큰만 보면 되므로 Kakao API 불필요 —
// 정규화 맵은 서버 address_converter._normalize_address 의 축약어 맵과 동일 규칙.
const REGION_ORDER = [
    '서울', '부산', '대구', '인천', '광주', '대전', '울산', '세종',
    '경기', '강원', '충북', '충남', '전북', '전남', '경북', '경남', '제주'
];
const REGION_CANON = {
    '서울': '서울', '서울특별시': '서울',
    '부산': '부산', '부산광역시': '부산',
    '대구': '대구', '대구광역시': '대구',
    '인천': '인천', '인천광역시': '인천',
    '광주': '광주', '광주광역시': '광주',
    '대전': '대전', '대전광역시': '대전',
    '울산': '울산', '울산광역시': '울산',
    '세종': '세종', '세종시': '세종', '세종특별자치시': '세종',
    '경기': '경기', '경기도': '경기',
    '강원': '강원', '강원도': '강원', '강원특별자치도': '강원',
    '충북': '충북', '충청북도': '충북',
    '충남': '충남', '충청남도': '충남',
    '전북': '전북', '전라북도': '전북', '전북특별자치도': '전북',
    '전남': '전남', '전라남도': '전남',
    '경북': '경북', '경상북도': '경북',
    '경남': '경남', '경상남도': '경남',
    '제주': '제주', '제주도': '제주', '제주특별자치도': '제주'
};

/**
 * 주소 첫 토큰으로 시/도(canonical) 판정. 미인식은 '기타'.
 * @param {string} address
 * @returns {string}
 */
function regionOf(address) {
    if (!address) return '기타';
    const token = String(address).trim().split(/\s+/)[0] || '';
    return REGION_CANON[token] || '기타';
}

/**
 * 정렬 순서용 시/도 인덱스. '기타'·미인식은 맨 뒤.
 * @param {string} canon
 * @returns {number}
 */
function regionIndex(canon) {
    const i = REGION_ORDER.indexOf(canon);
    return i === -1 ? 999 : i;
}

/**
 * 한 행(tr.construction-row)에서 캡처에 필요한 값만 추출.
 * 화면에 렌더된 실제 값(편집 중 미저장 날짜/메모 포함)을 읽는다.
 * @param {HTMLTableRowElement} tr
 * @returns {{customer:string, phone:string, address:string, product:string, shipping_date:string, scheduled_date:string, memo:string, is_as_schedule:boolean, is_factory2:boolean}}
 */
function extractRow(tr) {
    // 고객 셀 구조: td > .d-flex.align-items-center > div(outer) > [div(이름+아이콘), small(전화)]
    const customerWrap = tr.querySelector('td .d-flex.align-items-center');
    let customer = '';
    let phone = '';
    let isFactory2 = false;
    if (customerWrap) {
        const outer = customerWrap.querySelector('div');
        if (outer) {
            const nameNode = outer.querySelector('div'); // 이름 + 지방주문 아이콘(텍스트 없음)
            if (nameNode) {
                const nameClone = nameNode.cloneNode(true);
                const asBadge = nameClone.querySelector('.regional-as-schedule-badge');
                if (asBadge && asBadge.parentNode) asBadge.parentNode.removeChild(asBadge);
                const f2Badge = nameClone.querySelector('.badge.bg-warning');
                isFactory2 = !!f2Badge;
                if (f2Badge && f2Badge.parentNode) f2Badge.parentNode.removeChild(f2Badge);
                customer = (nameClone.textContent || '').trim();
            }
            const phoneNode = outer.querySelector('small');
            if (phoneNode) phone = (phoneNode.textContent || '').trim();
        }
    }

    // 주소·제품 셀 클래스: cell-wrap(현행)·text-truncate(과거) 둘 다 허용 — 클래스 개명에 export가 다시 깨지지 않게
    const truncCells = tr.querySelectorAll('td.cell-wrap, td.text-truncate');
    let address = '';
    let product = '';
    if (truncCells[0]) {
        address = (truncCells[0].getAttribute('title') || truncCells[0].textContent || '').trim();
    }
    if (truncCells[1]) {
        product = (truncCells[1].getAttribute('title') || truncCells[1].textContent || '').trim();
    }

    const shippingInput = tr.querySelector('input[data-field="shipping_scheduled_date"]');
    const scheduledInput = tr.querySelector('input[data-field="scheduled_date"]');
    const memoInput = tr.querySelector('textarea.regional-memo');

    return {
        customer: customer,
        phone: phone,
        address: address,
        product: product,
        shipping_date: shippingInput ? (shippingInput.value || '').trim() : '',
        scheduled_date: scheduledInput ? (scheduledInput.value || '').trim() : '',
        memo: memoInput ? (memoInput.value || '').trim() : '',
        is_as_schedule: tr.getAttribute('data-as-shipping-schedule') === 'true',
        is_factory2: isFactory2
    };
}

/**
 * 현재 보이는(필터 통과) 상차 행만 수집 → 상차일 기준으로 그룹 정렬.
 * 1차 상차일 오름차순(빈 상차일은 맨 뒤), 2차 지역(시/도) 순서,
 * 3차 설치일 오름차순(빈 설치일은 그룹 맨 뒤), 4차 주소 가나다순 tiebreak.
 * (백엔드 regional_dashboard shipping_alerts.sort와 동일 기준 — 화면·이미지 통일.)
 * @param {HTMLElement} card
 * @returns {Array}
 */
export function collectVisibleRows(card) {
    const rows = [];
    const trList = card.querySelectorAll('tbody tr.construction-row');
    Array.prototype.forEach.call(trList, function (tr) {
        if (tr.style.display === 'none') return; // 시공 구분 필터로 숨김
        const row = extractRow(tr);
        row.region = regionOf(row.address);
        rows.push(row);
    });
    rows.sort(function (a, b) {
        // 1차: 상차일 오름차순(YYYY-MM-DD 사전순=시간순). 빈 상차일은 맨 뒤.
        const sa = a.shipping_date || '';
        const sb = b.shipping_date || '';
        if (sa !== sb) {
            if (!sa) return 1;
            if (!sb) return -1;
            return sa < sb ? -1 : 1;
        }
        // 2차: 지역(시/도) 순서.
        const diff = regionIndex(a.region) - regionIndex(b.region);
        if (diff !== 0) return diff;
        // 3차: 설치일 오름차순. 빈 설치일은 그룹 맨 뒤('9999-12-31' 취급).
        const ia = a.scheduled_date || '9999-12-31';
        const ib = b.scheduled_date || '9999-12-31';
        if (ia !== ib) return ia < ib ? -1 : 1;
        // 4차: 주소 가나다순(동률 tiebreak).
        return a.address.localeCompare(b.address, 'ko');
    });
    return rows;
}
