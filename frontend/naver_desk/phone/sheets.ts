/** 아래에서 올라오는 시트를 열고 닫는다. 막 열린 시트는 잠깐 누름을 받지 않는다. */
import { focusQuietly } from '../lib/dom';
import { ASK_ARM_MS, takeAskOpener } from './ask';

/** 폰 아래 시트 → 여는 버튼·제목(초점 돌려주기). 2단계 상태 시트(wb-hsheet)는 따로 산다. */
export const SHEETS = {
    'wb-more': { opener: 'wb-more-open', title: 'wb-more-title' },
    'wb-asheet': { opener: 'wb-asheet-open', title: 'wb-asheet-title' },
    // 확인 시트(P0 · N-01·N-13) — 여는 버튼이 그때그때 달라 opener 는 askBack 이 든다.
    'wb-ask': { opener: '', title: 'wb-ask-title' }
};

/* 폰 P0 안전(2026-09-30 · 감사 원장 N-01·N-02·N-13·N-44). */
/** 시트가 열린 뒤 이 시간 동안은 시트 안 조작 버튼 누름을 버린다 — 더보기를 두 번 누르면 둘째
    누름이 그 자리에 막 뜬 항목을 누르던 자리(N-01). 닫기 버튼은 늘 산다. */
const SHEET_ARM_MS = 350;

/** 시트 id → 연 시각(ms). */
const sheetShownAt = {};

/**
 * 시트가 열린 뒤 잠금 시간(기본 SHEET_ARM_MS)이 지났나. 연 적이 없으면 지난 것으로 본다. 순수 함수 — Node 로 돌려 본다.
 *
 * @param {number|undefined} shownAt 연 시각(ms).
 * @param {number} now 지금(ms).
 * @param {number=} armMs 잠금 시간(ms). 없으면 SHEET_ARM_MS.
 * @returns {boolean}
 */
function sheetArmed(shownAt: string, now: number, armMs: number) {
    return !shownAt || now - shownAt >= (armMs || SHEET_ARM_MS);
}

/** 시트 안 조작 버튼을 시트가 막 열린 뒤에 눌렀나(닫기·그만두기 줄은 늘 산다). */
export function sheetTapTooSoon(btn: HTMLButtonElement) {
    const sheet = btn.closest<HTMLElement>('dialog');
    if (!sheet || !Object.prototype.hasOwnProperty.call(SHEETS, sheet.id)
        || btn.matches('.wb-hsheet__close, .wb-hsheet__dismiss')) {
        return false;
    }
    return !sheetArmed(sheetShownAt[sheet.id], Date.now(), sheet.id === 'wb-ask' ? ASK_ARM_MS : SHEET_ARM_MS);
}

/**
 * 누른 좌표가 시트 사각형 **밖**인가(= ::backdrop). `dialog` 자신이 눌린 것만으로는 바탕이 아니다 —
 * 안쪽 상자가 덮지 못한 시트 가장자리(손잡이 줄)도 dialog 로 잡힌다(N-44). 순수 함수 — Node 로 돌려 본다.
 *
 * @param {{left: number, top: number, right: number, bottom: number}} rect 시트 사각형.
 * @param {number} x
 * @param {number} y
 * @returns {boolean}
 */
export function backdropHit(rect: DOMRect, x: number, y: number) {
    return x < rect.left || x > rect.right || y < rect.top || y > rect.bottom;
}

export function showSheet(id: string) {
    const sheet = document.getElementById(id) as HTMLDetailsElement | null;
    const conf = SHEETS[id];
    if (!sheet || !conf) {
        return;
    }
    if (typeof sheet.showModal === 'function') {
        if (!sheet.open) {
            sheet.showModal();
        }
    } else {
        sheet.setAttribute('open', '');   // 옛 브라우저: 모달은 아니어도 내용은 보인다
    }
    sheetShownAt[id] = Date.now();        // 350ms 동안 안의 조작 버튼 누름을 버린다(N-01)
    const opener = document.getElementById(conf.opener);
    if (opener) {
        opener.setAttribute('aria-expanded', 'true');
    }
    focusQuietly(document.getElementById(conf.title));
}

export function closeSheet(id: string) {
    const sheet = document.getElementById(id) as HTMLDetailsElement | null;
    if (!sheet) {
        return;
    }
    if (typeof sheet.close === 'function' && sheet.open) {
        sheet.close();                     // close 이벤트 → onSheetClose
    } else if (sheet.hasAttribute('open')) {
        sheet.removeAttribute('open');
        onSheetClose({ target: sheet });
    }
}

/** 어떻게 닫혔든(Esc·닫기·바탕·대리 조작) 연 버튼으로 aria-expanded·초점을 돌려준다. */
export function onSheetClose(event: Event) {
    const sheet = event.target;
    const conf = sheet && sheet.id ? SHEETS[sheet.id] : null;
    // 전체 다시 그리기로 떨어져 나간 옛 시트는 무시한다 — 새 시트(와 옮겨 둔 카드)를 건드리지 않는다.
    if (!conf || !sheet.isConnected) {
        return;
    }
    if (sheet.id === 'wb-asheet') {
        homeIngestCard();
    }
    let opener = document.getElementById(conf.opener);
    if (sheet.id === 'wb-ask') {
        // Esc·바탕·그만두기로 닫혔으면 기다리던 조작은 버린다(확인은 runAsk 가 먼저 꺼내 간다).
        opener = takeAskOpener();
    }
    if (opener) {
        opener.setAttribute('aria-expanded', 'false');
        // close 는 비동기로 온다 — 그새 층이 닫혔으면(뒤로 가기) 숨은 버튼으로 초점을 빼앗지 않는다.
        if (opener.offsetParent !== null) {
            focusQuietly(opener);
        }
    }
}

/**
 * 수집 관리 시트 — 이력 탭의 **같은 카드**(#wb-ingest-status)를 시트 안으로 옮겨 보여 준다.
 * 복제하지 않는다: id(지금 수집·소급·만료일)가 두 벌이 되면 핸들러가 엉뚱한 칸을 문다.
 * 닫으면 homeIngestCard 가 제자리(시트 바로 뒤)로 돌려놓는다 — 데스크톱 배치가 그대로다.
 */
export function openAdminSheet() {
    const slot = document.getElementById('wb-asheet-slot');
    const card = document.getElementById('wb-ingest-status');
    if (!slot || !card) {
        return;
    }
    if (card.parentNode !== slot) {
        slot.appendChild(card);
    }
    showSheet('wb-asheet');
}

function homeIngestCard() {
    const sheet = document.getElementById('wb-asheet');
    const card = document.getElementById('wb-ingest-status');
    if (sheet && card && sheet.contains(card)) {
        sheet.insertAdjacentElement('afterend', card);
    }
}

/* ── 폰 이력 상태 시트 (2026-09-29 폰 2단계) ────────────────────────
   칩 8개를 접은 `상태:` 버튼이 여는 아래 시트. 네이티브 <dialog>.showModal() 이라
   바깥은 조작이 막히고(inert) Esc 는 브라우저가 닫는다. 시트 안의 줄은 칩과 같은 주소의
   평범한 링크라 가로채지 않는다 — 누르면 그 주소로 간다(필터 규칙은 서버·칩과 한 벌). */
let histSheetOpener = null;

export function openHistSheet(button: HTMLButtonElement) {
    const sheet = document.getElementById('wb-hsheet') as HTMLDetailsElement | null;
    if (!sheet) {
        return;
    }
    histSheetOpener = button;
    if (typeof sheet.showModal === 'function') {
        if (!sheet.open) {
            sheet.showModal();
        }
    } else {
        sheet.setAttribute('open', '');   // 옛 브라우저: 모달은 아니어도 목록은 보인다
    }
    button.setAttribute('aria-expanded', 'true');
    // 열 때 첫 제목으로 — 읽기 프로그램이 "상태로 거르기" 부터 읽는다.
    const title = document.getElementById('wb-hsheet-title');
    if (title) {
        try { title.focus({ preventScroll: true }); } catch (e) { title.focus(); }
    }
}

export function closeHistSheet() {
    const sheet = document.getElementById('wb-hsheet') as HTMLDetailsElement | null;
    if (!sheet) {
        return;
    }
    if (typeof sheet.close === 'function' && sheet.open) {
        sheet.close();                     // close 이벤트 → onHistSheetClose
    } else {
        sheet.removeAttribute('open');
        onHistSheetClose({ target: sheet });
    }
}

/** 어떻게 닫혔든(Esc·닫기·바탕) 연 버튼으로 포커스와 aria-expanded 를 돌려준다. */
export function onHistSheetClose(event: Event) {
    if (!event.target || event.target.id !== 'wb-hsheet') {
        return;
    }
    const opener = histSheetOpener || document.getElementById('wb-hsheet-open');
    histSheetOpener = null;
    if (opener) {
        opener.setAttribute('aria-expanded', 'false');
        try { opener.focus({ preventScroll: true }); } catch (e) { opener.focus(); }
    }
}
