/** 아래에서 올라오는 시트를 열고 닫는다. 막 열린 시트는 잠깐 누름을 받지 않는다. */
import { focusQuietly } from '../lib/dom';
import { ASK_ARM_MS, takeAskOpener } from './ask';

/** 아래에서 올라오는 창마다 여는 단추와 제목. 묻는 창은 여는 단추가 그때그때 달라 비워 둔다. */
export const SHEETS: Record<string, { opener: string; title: string }> = {
    'wb-more': { opener: 'wb-more-open', title: 'wb-more-title' },
    'wb-asheet': { opener: 'wb-asheet-open', title: 'wb-asheet-title' },
    'wb-ask': { opener: '', title: 'wb-ask-title' }
};

/** 창이 막 열렸을 때 누름을 받지 않는 시간. 여는 단추를 두 번 누르면 둘째가 그 자리에 뜬 것을 누른다. */
const SHEET_ARM_MS = 350;

/** 창마다 연 시각. */
const sheetShownAt: Record<string, number> = {};

/** 누름을 받아도 되는지. 연 적이 없으면 받는다. */
function sheetArmed(shownAt: number | undefined, now: number, armMs: number) {
    return !shownAt || now - shownAt >= armMs;
}

/** 막 열린 창의 단추를 눌렀는지. 닫는 단추는 늘 받는다. */
export function sheetTapTooSoon(btn: HTMLButtonElement) {
    const sheet = btn.closest<HTMLElement>('dialog');
    if (!sheet || !Object.prototype.hasOwnProperty.call(SHEETS, sheet.id)
        || btn.matches('.wb-hsheet__close, .wb-hsheet__dismiss')) {
        return false;
    }
    return !sheetArmed(sheetShownAt[sheet.id], Date.now(), sheet.id === 'wb-ask' ? ASK_ARM_MS : SHEET_ARM_MS);
}

/** 누른 자리가 창의 바깥인지. */
export function backdropHit(rect: DOMRect, x: number, y: number) {
    return x < rect.left || x > rect.right || y < rect.top || y > rect.bottom;
}

/** 뒤의 화면을 막고 연다. 그럴 수 없는 옛 브라우저에서는 보이기만 한다. */
function showDialog(sheet: HTMLDialogElement): void {
    if (typeof sheet.showModal !== 'function') {
        sheet.setAttribute('open', '');
    } else if (!sheet.open) {
        sheet.showModal();
    }
}

export function showSheet(id: string) {
    const sheet = document.getElementById(id) as HTMLDialogElement | null;
    const conf = SHEETS[id];
    if (!sheet || !conf) {
        return;
    }
    showDialog(sheet);
    sheetShownAt[id] = Date.now();
    const opener = document.getElementById(conf.opener);
    if (opener) {
        opener.setAttribute('aria-expanded', 'true');
    }
    focusQuietly(document.getElementById(conf.title));
}

export function closeSheet(id: string) {
    const sheet = document.getElementById(id) as HTMLDialogElement | null;
    if (!sheet) {
        return;
    }
    if (typeof sheet.close === 'function' && sheet.open) {
        sheet.close(); // 닫히면 onSheetClose 가 불린다
    } else if (sheet.hasAttribute('open')) {
        sheet.removeAttribute('open');
        onSheetClose({ target: sheet });
    }
}

/** 어떻게 닫혔든 연 단추로 커서를 돌려준다. */
export function onSheetClose(event: { target: EventTarget | null }) {
    const sheet = event.target as HTMLElement | null;
    const conf = sheet && sheet.id ? SHEETS[sheet.id] : null;
    // 화면을 새로 그리며 떨어져 나간 옛 창이면 새 창을 건드리지 않는다.
    if (!conf || !sheet || !sheet.isConnected) {
        return;
    }
    if (sheet.id === 'wb-asheet') {
        homeIngestCard();
    }
    let opener = document.getElementById(conf.opener);
    if (sheet.id === 'wb-ask') {
        // 그만두고 닫았으면 묻던 일을 버린다. 하겠다고 눌렀을 때는 runAsk 가 먼저 꺼내 갔다.
        opener = takeAskOpener();
    }
    if (opener) {
        opener.setAttribute('aria-expanded', 'false');
        // 닫혔다는 신호는 조금 늦게 온다. 그사이 단추가 숨었으면 커서를 옮기지 않는다.
        if (opener.offsetParent !== null) {
            focusQuietly(opener);
        }
    }
}

/** 수집 관리 카드를 이력 탭에서 창 안으로 옮겨 보여 준다. 닫으면 제자리로 돌려놓는다. */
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

/** 이력의 상태 창을 연 단추. */
let histSheetOpener: HTMLElement | null = null;

export function openHistSheet(button: HTMLButtonElement) {
    const sheet = document.getElementById('wb-hsheet') as HTMLDialogElement | null;
    if (!sheet) {
        return;
    }
    histSheetOpener = button;
    showDialog(sheet);
    button.setAttribute('aria-expanded', 'true');
    focusQuietly(document.getElementById('wb-hsheet-title'));
}

export function closeHistSheet() {
    const sheet = document.getElementById('wb-hsheet') as HTMLDialogElement | null;
    if (!sheet) {
        return;
    }
    if (typeof sheet.close === 'function' && sheet.open) {
        sheet.close(); // 닫히면 onHistSheetClose 가 불린다
    } else {
        sheet.removeAttribute('open');
        onHistSheetClose({ target: sheet });
    }
}

/** 어떻게 닫혔든 연 단추로 커서를 돌려준다. */
export function onHistSheetClose(event: { target: EventTarget | null }) {
    if (!event.target || (event.target as HTMLElement).id !== 'wb-hsheet') {
        return;
    }
    const opener = histSheetOpener || document.getElementById('wb-hsheet-open');
    histSheetOpener = null;
    if (opener) {
        opener.setAttribute('aria-expanded', 'false');
        focusQuietly(opener);
    }
}
