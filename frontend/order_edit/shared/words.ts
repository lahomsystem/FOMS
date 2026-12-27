/** 글자와 연락처를 다듬고 참 · 거짓 값을 읽는다. */
import type { FlagValue } from './types';

const _ERP_KST_FMT = (function () {
    try {
        return new Intl.DateTimeFormat("en-CA", {
            timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit",
            hour: "2-digit", minute: "2-digit", hourCycle: "h23"
        });
    } catch (e) {
        return null;
    }
})();

/** 저장된 시각을 한국 시각 'YYYY-MM-DD HH:MM' 으로 바꾼다. 시간대가 적혀 있지 않으면 세계 표준시로 본다. */
export function erpToKstMinute(value: string | null | undefined): string {
    const raw = String(value || "");
    if (!raw) return "";
    let iso = raw.replace(" ", "T");
    if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(iso)) iso += "Z";
    const d = new Date(iso);
    if (!_ERP_KST_FMT || isNaN(d.getTime())) return raw.replace("T", " ").slice(0, 16);
    const p: Partial<Record<Intl.DateTimeFormatPartTypes, string>> = {};
    _ERP_KST_FMT.formatToParts(d).forEach(function (part) { p[part.type] = part.value; });
    return p.year + "-" + p.month + "-" + p.day + " " + p.hour + ":" + p.minute;
}

export function erpBoolConfirmed(v: FlagValue): boolean {
    if (v === true || v === 1) return true;
    if (v === false || v === 0 || v == null) return false;
    if (typeof v === "string") {
        const s = v.trim().toLowerCase();
        return s === "true" || s === "1" || s === "yes" || s === "on";
    }
    return false;
}

function ownEscapeHtml(text: string | null | undefined): string {
    if (!text) return "";
    const div = document.createElement("div");
    div.textContent = String(text);
    return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

const page: Window & { escapeHtml?: (text: string) => string } = window;

/** 알림 창 스크립트도 같은 이름을 건다. 그쪽이 먼저 걸었으면 그것을 쓴다. */
export const escapeHtml = page.escapeHtml || ownEscapeHtml;

export function formatPhoneAuto(value: string | null | undefined): string {
    const digits = String(value || "").replace(/[^0-9]/g, "");
    // 서울 국번은 두 자리다(서버가 적는 모양과 같다). 9자리는 예전처럼 적은 그대로 둔다.
    if (digits.length === 10 && digits.startsWith("02")) {
        return "02-" + digits.slice(2, 6) + "-" + digits.slice(6);
    }
    if (digits.length === 11) {
        return (
            digits.slice(0, 3) +
            "-" +
            digits.slice(3, 7) +
            "-" +
            digits.slice(7, 11)
        );
    }
    if (digits.length === 10) {
        return (
            digits.slice(0, 3) +
            "-" +
            digits.slice(3, 6) +
            "-" +
            digits.slice(6, 10)
        );
    }
    return value || "";
}

/** 연락처 칸에 번호 말고 메모도 적혀 있나(숫자 · 빈칸 · 번호에 쓰는 기호가 아닌 글자). */
export function erpPhoneHasMemo(value: string | null | undefined): boolean {
    return /[^0-9\s()+.-]/.test(String(value || ""));
}
