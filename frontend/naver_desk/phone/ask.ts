/** 네이버로 보내기 전에 휴대폰에서 한 번 더 묻는 시트. */
import { setText } from '../lib/dom';
import { submitBackfill } from '../manage/backfill';
import { submitRunNow } from '../manage/run_now';
import { paneLeadId } from '../pane/load';
import { paneActionButton } from './primary';
import { closeSheet, showSheet } from './sheets';

/** 묻는 창은 여는 단추와 같은 자리에 뜬다. 한 번 더 눌러도 바로 보내지지 않게 1초 동안 누름을 받지 않는다. */
export const ASK_ARM_MS = 1000;

/** 묻고 있는 일. 집 번호가 있으면 그 집이 그대로 열려 있을 때만 한다. */
interface Pending {
    run(): void;
    linkId: string;
}

/** 묻는 창에 적을 것. */
interface AskSpec extends Pending {
    title: string;
    who: string;
    facts: string[];
    go: string;
    cancel: string;
    back: HTMLElement | null;
}

export let askPending: Pending | null = null;
/** 창이 닫히면 커서를 돌려줄 단추. */
let askBack: HTMLElement | null = null;

/** 묻던 일을 없던 것으로 한다. */
export function dropAsk() {
    askPending = null;
}

/** 묻던 일을 버리고, 시트를 열었던 단추를 한 번만 내준다. */
export function takeAskOpener() {
    const opener = askBack;
    askPending = null;
    askBack = null;
    return opener;
}

/** 네이버로 나가서 되돌릴 수 없는 단추. */
export const NAVER_SEND_IDS = ['wb-confirm', 'wb-dispatch', 'wb-cancel', 'wb-return', 'wb-return-reject',
                      'wb-cancel-approve', 'wb-return-approve-btn'];

/** 폰에서 한 번 더 묻는 단추와 그 글. */
const ASK_COPY: Record<string, Pick<AskSpec, 'title' | 'go' | 'cancel' | 'facts'>> = {
    'wb-review-done': {
        title: '확인 완료로 표시할까요?', go: '확인 완료로 표시', cancel: '그만두기',
        facts: ['네이버에는 아무것도 보내지 않아요.',
                '이 주문을 ‘확인함’으로 표시해요. 발주확인이 남아 있으면 목록에는 계속 보여요.',
                '표시한 뒤에는 이 화면에서 되돌릴 수 없어요.']
    },
    'wb-refresh': {
        title: '네이버에서 다시 읽을까요?', go: '다시 읽기', cancel: '그만두기',
        facts: ['네이버에는 아무것도 보내지 않아요. 최신 상태만 받아와요.',
                '처음 보는 취소·반품이 있으면 담당자·관리자에게 알림이 가요.']
    }
};

/** 묻는 글이 정해진 단추면 어느 집인지 적어 묻고, 누르면 그때의 본래 단추를 대신 누른다. 물었으면 참이다. */
export function askForPaneAction(target: HTMLElement): boolean {
    const copy = ASK_COPY[target.id];
    if (!copy) {
        return false;
    }
    const id = target.id;
    const name = document.getElementById('wb-layer-name');
    const state = document.getElementById('wb-layer-state');
    const who = [name ? (name.textContent as string).trim() + ' 주문' : '', state ? (state.textContent as string).trim() : '']
        .filter(Boolean).join(' · ');
    return openAsk({
        title: copy.title, who: who, facts: copy.facts, go: copy.go, cancel: copy.cancel,
        linkId: paneLeadId(), back: document.getElementById('wb-more-open'),
        run: function () {
            const again = paneActionButton(id);
            if (again && !again.disabled) {
                again.click();
            }
        }
    });
}

/** 묻는 창을 채워 연다. 창이 없으면 거짓이고, 부르는 쪽이 묻지 않고 한다. */
function openAsk(spec: AskSpec): boolean {
    const sheet = document.getElementById('wb-ask');
    const facts = document.getElementById('wb-ask-facts');
    if (!sheet || !facts) {
        return false;
    }
    setText('wb-ask-title', spec.title);
    setText('wb-ask-who', spec.who || '');
    facts.textContent = '';
    (spec.facts || []).forEach(function (text: string) {
        const li = document.createElement('li');
        li.textContent = text;
        facts.appendChild(li);
    });
    setText('wb-ask-go', spec.go);
    setText('wb-ask-cancel', spec.cancel || '그만두기');
    askPending = { run: spec.run, linkId: spec.linkId || '' };
    askBack = spec.back || null;
    showSheet('wb-ask');
    return true;
}

/** 묻는 창에서 하겠다고 눌렀다. 그사이 다른 집으로 넘어갔으면 하지 않는다. */
export function runAsk() {
    const pending = askPending;
    askPending = null;
    closeSheet('wb-ask');
    if (!pending || (pending.linkId && pending.linkId !== paneLeadId())) {
        return;
    }
    pending.run();
}

/** 폰의 수집 관리 창 안에 있는 단추인지. 글이 달라진다. */
function inAdminSheet(btn: HTMLButtonElement) {
    return !!(btn && btn.closest && btn.closest<HTMLElement>('#wb-asheet'));
}

/** `지금 수집` 은 무엇을 받아오는지 먼저 알리고 묻는다. */
export function askRunNow(btn: HTMLButtonElement) {
    const inSheet = inAdminSheet(btn);
    const cell = btn.closest<HTMLElement>('.wb-ingest__cell');
    const since = cell ? cell.querySelector<HTMLElement>('.wb-ingest__phone') : null;
    openAsk({
        title: '지금 새 주문을 받아올까요?',
        who: since ? (since.textContent as string).trim() : '',
        facts: ['네이버에는 아무것도 보내지 않아요.',
                inSheet ? '시트를 닫아도 계속 받아요. 끝나면 이 시트에 결과가 보여요.'
                    : '끝나면 버튼 아래 줄에 결과가 보여요.',
                '처음 보는 취소·반품이 있으면 담당자·관리자에게 알림이 가요.'],
        go: '지금 받아오기', cancel: '그만두기', linkId: '', back: btn,
        run: function () { submitRunNow(btn); }
    }) || submitRunNow(btn);
}

/** `과거 긁어오기` 는 기간과 걸리는 시간을 먼저 알리고 묻는다. 빈 칸이 있으면 묻지 않고 받는 쪽이 알려 준다. */
export function askBackfill(btn: HTMLButtonElement) {
    const from = document.getElementById('wb-backfill-from') as HTMLInputElement | null;
    const to = document.getElementById('wb-backfill-to') as HTMLInputElement | null;
    const fromValue = from ? String(from.value || '') : '';
    const toValue = to ? String(to.value || '') : '';
    if (!fromValue || !toValue) {
        submitBackfill(btn);
        return;
    }
    openAsk(backfillSpec(btn, fromValue, toValue)) || submitBackfill(btn);
}

function backfillSpec(btn: HTMLButtonElement, fromValue: string, toValue: string): AskSpec {
    const days = rangeDays(fromValue, toValue);
    return {
        title: days > 0 ? '과거 주문 ' + days + '일치를 가져올까요?' : '과거 주문을 가져올까요?',
        who: fromValue + ' ~ ' + toValue + (days > 0 ? ' · ' + days + '일' : ''),
        facts: ['이미 받은 주문은 건너뛰어요 — 두 번 들어오지 않아요.',
                inAdminSheet(btn) ? '하루씩 훑어서 몇 분 걸려요. 시트를 닫아도 계속돼요.'
                    : '하루씩 훑어서 몇 분 걸려요. 진행은 버튼 아래 줄에 보여요.',
                '‘받아온 시각’은 바뀌지 않아요.',
                '네이버에는 아무것도 보내지 않아요.'],
        go: days > 0 ? days + '일치 가져오기' : '지난 주문 가져오기', cancel: '그만두기', linkId: '', back: btn,
        run: function () { submitBackfill(btn); }
    };
}

/** 두 날짜 사이의 날수. 양 끝을 모두 센다. 읽을 수 없으면 0 이고, 기간이 맞는지는 서버가 본다. */
function rangeDays(fromValue: string, toValue: string) {
    const start = Date.parse(String(fromValue) + 'T00:00:00Z');
    const end = Date.parse(String(toValue) + 'T00:00:00Z');
    if (isNaN(start) || isNaN(end) || end < start) {
        return 0;
    }
    return Math.round((end - start) / 86400000) + 1;
}
