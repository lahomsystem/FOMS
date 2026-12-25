/** 담당자와 시공자 이름을 나누고 합친다. */
import type { OrderDocument, WorkerEntry, WorkerNames } from './types';

/** 괄호 밖에 있는 구분자에서만 나눈다. "홍길동(2번, 3번)" 은 한 사람이다. 구분자는 `",\n"` 처럼 한 글자씩 이어 적는다. */
export function erpSplitNamesOutsideParens(text: string | null | undefined, separators: string): string[] {
    const parts: string[] = [];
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

export function erpNormalizeConstructionWorkers(value: WorkerNames): string[] {
    let rawValues: WorkerEntry[];
    if (Array.isArray(value)) {
        rawValues = value;
    } else {
        rawValues = erpSplitNamesOutsideParens(value || "", ",\n");
    }
    const workers: string[] = [];
    rawValues.forEach(function (item) {
        let rawName = item;
        if (item && typeof item === "object") {
            rawName = item.name || item.text || item.value || "";
        }
        const name = String(rawName || "").trim();
        if (name && workers.indexOf(name) === -1) workers.push(name);
    });
    return workers;
}

export function erpFormatConstructionWorkers(value: WorkerNames): string {
    return erpNormalizeConstructionWorkers(value).join("\n");
}

/**
 * 주소와 상세주소를 편집 칸 하나에 넣을 글로 합친다. 밖에서 모아 온 주문과 옛 주문은 전체 주소에 상세주소가 이미 들어 있는데도
 * 상세주소 칸이 따로 차 있다. 그대로 이으면 동 · 호수가 두 번 적힌 채 저장되므로, 이미 그 글로 끝나면 붙이지 않는다.
 */
export function erpJoinSiteAddress(full: string | null | undefined, detail: string | null | undefined): string {
    const base = (full || '').trim();
    const extra = (detail || '').trim();
    if (!extra) return base;
    if (!base) return extra;
    return base.endsWith(extra) ? base : (base + ' ' + extra);
}

/**
 * 담당자 모두의 이름을 대표부터 준다. 서버가 읽는 규칙과 같다. 대표 이름이 명단에 있으면 맨 앞으로 옮기고, 없으면 명단을 버리고
 * 대표 칸만 쓴다. 옛 주문은 대표 칸에 "홍길동, 김철수" 처럼 여럿을 적었으므로 나눈다.
 */
export function erpManagerNamesFromSd(sd: OrderDocument | null | undefined): string[] {
    const manager = sd && sd.parties ? sd.parties.manager : null;
    const rawName = manager && typeof manager === 'object' ? manager.name : manager;
    const primary = erpNormalizeConstructionWorkers(erpSplitNamesOutsideParens(String(rawName || ''), ',/\n'));
    const names = erpNormalizeConstructionWorkers(manager && typeof manager === 'object' ? manager.names || [] : []);
    const [first] = primary;
    if (first === undefined) return [];
    if (primary.length === 1 && names.indexOf(first) !== -1) {
        return [first].concat(names.filter(function (n) { return n !== first; }));
    }
    return primary;
}
