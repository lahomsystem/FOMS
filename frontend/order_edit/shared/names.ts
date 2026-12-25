/** 담당자와 시공자 이름을 나누고 합친다. */

/**
 * 괄호 밖 구분자에서만 나눈다 — "백재현(2번, 3번)" 은 한 사람이다(MULTI-MGR-01, 운영 #5579).
 * @param {string} text 나눌 글
 * @param {string} separators 구분자 글자들(예: 쉼표와 줄바꿈)
 * @returns {string[]}
 */
export function erpSplitNamesOutsideParens(text, separators) {
    const parts = [];
    let buf = "";
    let depth = 0;
    String(text == null ? "" : text).split("").forEach(function (ch) {
        if (ch === "(") depth += 1;
        else if (ch === ")" && depth > 0) depth -= 1;
        if (depth === 0 && separators.indexOf(ch) !== -1) {
            parts.push(buf);
            buf = "";
        } else {
            buf += ch;
        }
    });
    parts.push(buf);
    return parts;
}

export const erpNormalizeConstructionWorkers =
    window.erpNormalizeConstructionWorkers ||
    function erpNormalizeConstructionWorkers(value) {
        let rawValues;
        if (Array.isArray(value)) {
            rawValues = value;
        } else {
            rawValues = erpSplitNamesOutsideParens(value || "", ",\n");
        }
        const workers = [];
        rawValues.forEach(function (item) {
            let rawName = item;
            if (item && typeof item === "object") {
                rawName = item.name || item.text || item.value || "";
            }
            const name = String(rawName || "").trim();
            if (name && workers.indexOf(name) === -1) workers.push(name);
        });
        return workers;
    };

export const erpFormatConstructionWorkers =
    window.erpFormatConstructionWorkers ||
    function erpFormatConstructionWorkers(value) {
        return erpNormalizeConstructionWorkers(value).join("\n");
    };

/**
 * 주소와 상세주소를 편집용 한 칸 문자열로 합친다 (ADDR-DUP-01).
 *
 * FOMS 정본 형태는 address_full 이 이미 상세주소를 품고 address_detail 은 빈 값이지만,
 * 외부 수집분·옛 문서에는 둘 다 들어 있는 행이 있다. 그대로 이어 붙이면 같은 동·호수가
 * 두 번 붙고, 저장 시 그 문자열이 주소로 굳는다(2026-08-14 운영 실측:
 * "… 103동 605호 103동 605호"). full 이 이미 detail 로 끝나면 붙이지 않는다.
 *
 * @param {string} full 전체 주소(address_full 또는 address_main).
 * @param {string} detail 상세주소(address_detail).
 * @returns {string} 편집 칸에 넣을 주소 문자열.
 */
export function erpJoinSiteAddress(full, detail) {
    const base = (full || '').trim();
    const extra = (detail || '').trim();
    if (!extra) return base;
    if (!base) return extra;
    return base.endsWith(extra) ? base : (base + ' ' + extra);
}

/**
 * 주문 sd 의 담당자 전체 명단(대표가 맨 앞) — 서버 order_manager_names 와 같은 규칙(MULTI-MGR-01).
 * name 이 정본이다: name 이 names 안에 있으면 맨 앞으로, 없으면 name 만(옛 "김, 이" 한 칸은 나눈다).
 * @param {Object} sd structured_data
 * @returns {string[]}
 */
export function erpManagerNamesFromSd(sd) {
    const manager = sd && sd.parties ? sd.parties.manager : null;
    const rawName = manager && typeof manager === 'object' ? manager.name : manager;
    const primary = erpNormalizeConstructionWorkers(erpSplitNamesOutsideParens(String(rawName || ''), ',/\n'));
    const names = erpNormalizeConstructionWorkers(manager && typeof manager === 'object' ? manager.names || [] : []);
    if (!primary.length) return [];
    if (primary.length === 1 && names.indexOf(primary[0]) !== -1) {
        return [primary[0]].concat(names.filter(function (n) { return n !== primary[0]; }));
    }
    return primary;
}
