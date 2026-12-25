/** 네이버로 보내기 전에 휴대폰에서 한 번 더 묻는 시트. */
import { setText } from '../lib/dom';
import { submitBackfill } from '../manage/backfill';
import { submitRunNow } from '../manage/run_now';
import { paneLeadId } from '../pane/load';
import { paneActionButton } from './primary';
import { closeSheet, showSheet } from './sheets';

/** 확인 시트(wb-ask)는 더 길게 잠근다 — 여는 버튼과 `가져오기`·`표시` 가 같은 자리에 뜬다. "안 눌렸나?" 하고
    0.4~0.6초 뒤 한 번 더 누르면 350ms 잠금이 이미 풀려 되돌릴 수 없는 일이 시작됐다(재감사 R-02). */
export const ASK_ARM_MS = 1000;

/** 확인 시트가 기다리는 조작: {run, linkId}. linkId 가 있으면 그 주문이 그대로일 때만 누른다. */
export let askPending = null;
/** 확인 시트가 닫히면 초점을 돌려줄 버튼. */
let askBack = null;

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
/** 네이버로 나가는(되돌릴 수 없는) pane 원래 버튼. 모달 문장 '네이버로 나가는 호출이라 되돌릴 수
    없습니다' 의 짝이다. 주문 만들기는 FOMS 안의 일이라 여기 없다(create-order 라우트). */
export const NAVER_SEND_IDS = ['wb-confirm', 'wb-dispatch', 'wb-cancel', 'wb-return', 'wb-return-reject',
                      'wb-cancel-approve', 'wb-return-approve-btn'];

/** 폰에서 확인 시트를 거치는 pane 버튼과 그 문장. 사실은 원래 버튼 title·라우트가 지키는 것만 쓴다 —
    확인 완료를 무르는 라우트는 없다(되돌리기 토스트를 만들지 않은 이유). */
const ASK_COPY = {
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

/**
 * 폰 확인 시트 — ASK_COPY 에 있는 pane 버튼이면 주문 이름을 달아 묻고, `확인` 을 누르면 그때의
 * 원래 버튼을 누른다. 그새 다른 주문으로 넘어갔으면(N-02) 누르지 않는다(runAsk).
 *
 * @param {HTMLElement} target pane 원래 버튼.
 * @returns {boolean} 확인 시트를 열었으면 true.
 */
export function askForPaneAction(target: string) {
    const copy = ASK_COPY[target.id];
    if (!copy) {
        return false;
    }
    const id = target.id;
    const name = document.getElementById('wb-layer-name');
    const state = document.getElementById('wb-layer-state');
    const who = [name ? name.textContent.trim() + ' 주문' : '', state ? state.textContent.trim() : '']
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

/**
 * 확인 시트를 채워 연다. 글자는 textContent 로만 넣는다.
 *
 * @param {{title: string, who: string, facts: Array<string>, go: string, cancel: string,
 *          linkId: string, back: ?HTMLElement, run: function()}} spec
 * @returns {boolean} 시트가 있어 열었으면 true(없으면 호출자가 예전 길로 간다).
 */
function openAsk(spec) {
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

/** 확인 시트의 `확인` — 시트를 닫고, 물은 주문이 아직 그 주문일 때만 조작을 누른다. */
export function runAsk() {
    const pending = askPending;
    askPending = null;
    closeSheet('wb-ask');
    if (!pending || (pending.linkId && pending.linkId !== paneLeadId())) {
        return;
    }
    pending.run();
}

/** 폰 관리 시트 안의 버튼인가 — 확인 문장의 `시트` 말을 고른다. 확인은 폰·PC 모두 거친다(N-13 · PC 다듬기). */
function inAdminSheet(btn: HTMLButtonElement) {
    return !!(btn && btn.closest && btn.closest<HTMLElement>('#wb-asheet'));
}

/** `지금 수집` — 무엇을 받아오는지 먼저 묻는다(폰 N-13 · PC 는 2026-09-29 사용자 결정 ③). */
export function askRunNow(btn: HTMLButtonElement) {
    const inSheet = inAdminSheet(btn);
    const cell = btn.closest<HTMLElement>('.wb-ingest__cell');
    const since = cell ? cell.querySelector<HTMLElement>('.wb-ingest__phone') : null;
    openAsk({
        title: '지금 새 주문을 받아올까요?',
        who: since ? since.textContent.trim() : '',
        // 스윕은 조회만 한다(ingest.sync_naver_orders: 변경 목록·상세 조회). 새 취소·반품 알림은 스윕이 만든다.
        facts: ['네이버에는 아무것도 보내지 않아요.',
                // PC 는 결과가 버튼 아래 안내 줄(setRunNote)에 나온다.
                inSheet ? '시트를 닫아도 계속 받아요. 끝나면 이 시트에 결과가 보여요.'
                    : '끝나면 버튼 아래 줄에 결과가 보여요.',
                '처음 보는 취소·반품이 있으면 담당자·관리자에게 알림이 가요.'],
        go: '지금 받아오기', cancel: '그만두기', linkId: '', back: btn,
        run: function () { submitRunNow(btn); }
    }) || submitRunNow(btn);
}

/** `과거 긁어오기` — 기간·일수·걸리는 시간을 먼저 말하고 묻는다(폰 N-13 · PC 는 사용자 결정 ③). */
export function askBackfill(btn: HTMLButtonElement) {
    const from = document.getElementById('wb-backfill-from') as HTMLInputElement | null;
    const to = document.getElementById('wb-backfill-to') as HTMLInputElement | null;
    const fromValue = from ? String(from.value || '') : '';
    const toValue = to ? String(to.value || '') : '';
    // 빈 칸이면 묻지 않는다 — submitBackfill 이 그 자리에서 안내한다(규칙 한 벌).
    if (!fromValue || !toValue) {
        submitBackfill(btn);
        return;
    }
    const days = rangeDays(fromValue, toValue);
    openAsk({
        title: days > 0 ? '과거 주문 ' + days + '일치를 가져올까요?' : '과거 주문을 가져올까요?',
        who: fromValue + ' ~ ' + toValue + (days > 0 ? ' · ' + days + '일' : ''),
        // 셋 다 코드가 지키는 사실이다 — 관리 시트 확인 줄(wb-backfill__confirm)과 같은 근거.
        facts: ['이미 받은 주문은 건너뛰어요 — 두 번 들어오지 않아요.',
                inAdminSheet(btn) ? '하루씩 훑어서 몇 분 걸려요. 시트를 닫아도 계속돼요.'
                    : '하루씩 훑어서 몇 분 걸려요. 진행은 버튼 아래 줄에 보여요.',
                '‘받아온 시각’은 바뀌지 않아요.',
                '네이버에는 아무것도 보내지 않아요.'],
        go: days > 0 ? days + '일치 가져오기' : '지난 주문 가져오기', cancel: '그만두기', linkId: '', back: btn,
        run: function () { submitBackfill(btn); }
    }) || submitBackfill(btn);
}

/**
 * 날짜 두 칸(YYYY-MM-DD)의 일수(양 끝 포함). 읽을 수 없으면 0 — 구간 판정은 서버 몫이다
 * (backfill.validate_range). 순수 함수 — Node 로 돌려 본다.
 */
function rangeDays(fromValue: string, toValue: string) {
    const start = Date.parse(String(fromValue) + 'T00:00:00Z');
    const end = Date.parse(String(toValue) + 'T00:00:00Z');
    if (isNaN(start) || isNaN(end) || end < start) {
        return 0;
    }
    return Math.round((end - start) / 86400000) + 1;
}
