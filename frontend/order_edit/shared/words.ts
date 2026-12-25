/** 글자와 연락처를 다듬고 참 · 거짓 값을 읽는다. */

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

/** 저장 시각(naive=UTC, 오프셋 있으면 그대로)을 KST 'YYYY-MM-DD HH:MM' 로. */
export function _erpToKstMinute(value) {
    const raw = String(value || "");
    if (!raw) return "";
    let iso = raw.replace(" ", "T");
    if (!/(Z|[+-]\d{2}:?\d{2})$/i.test(iso)) iso += "Z";
    const d = new Date(iso);
    if (!_ERP_KST_FMT || isNaN(d.getTime())) return raw.replace("T", " ").slice(0, 16);
    const p = {};
    _ERP_KST_FMT.formatToParts(d).forEach(function (part) { p[part.type] = part.value; });
    return p.year + "-" + p.month + "-" + p.day + " " + p.hour + ":" + p.minute;
}

export const _erpBoolConfirmed =
    window._erpBoolConfirmed ||
    function _erpBoolConfirmed(v) {
        if (v === true || v === 1) return true;
        if (v === false || v === 0 || v == null) return false;
        if (typeof v === "string") {
            const s = v.trim().toLowerCase();
            return s === "true" || s === "1" || s === "yes" || s === "on";
        }
        return false;
    };

export const escapeHtml =
    window.escapeHtml ||
    function escapeHtml(text) {
        if (!text) return "";
        const div = document.createElement("div");
        div.textContent = String(text);
        return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    };

export const formatPhoneAuto =
    window.formatPhoneAuto ||
    function formatPhoneAuto(value) {
        const digits = String(value || "").replace(/[^0-9]/g, "");
        // 서울 국번은 두 자리다(서버 format_phone_filter 와 같은 모양). 9자리는 예전처럼 적은 그대로 둔다.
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
    };

/** 연락처 칸에 번호 말고 메모도 적혀 있나(숫자 · 빈칸 · 번호에 쓰는 기호가 아닌 글자). */
export function erpPhoneHasMemo(value) {
    return /[^0-9\s()+.-]/.test(String(value || ""));
}
