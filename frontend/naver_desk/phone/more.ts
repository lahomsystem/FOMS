/** 그 밖의 일을 모아 둔 더 보기 시트. */
import { setText } from '../lib/dom';
import { NAVER_SEND_IDS } from './ask';
import { buttonLabel } from './primary';
import { showSheet } from './sheets';

/** 더 할 일 시트 줄마다 붙는 결과 한 줄(네이버에 보냄/안 보냄). */
const MORE_FX_SEND = '네이버로 보냄 · 되돌릴 수 없음';
const MORE_FX_QUIET = '네이버에 안 보냄';

/**
 * 더 할 일 시트 — 주 버튼을 뺀 pane 액션 버튼 전부를 **지금 pane 에서** 다시 만든다(대리 버튼).
 * 못 누르는 것은 숨기지 않고 aria-disabled 로 흐리게, 원래 버튼이 든 이유(title)를 한 줄로
 * 붙이고 aria-describedby 로 잇는다. 글자는 textContent 로만 넣는다.
 */
export function openMoreSheet() {
    // pane 을 불러오는 동안은 열지 않는다 — 열면 제목·줄이 이전 주문이다(N-02).
    const opener = document.getElementById('wb-more-open');
    if (opener && opener.getAttribute('aria-disabled') === 'true') {
        return;
    }
    if (fillMoreSheet()) {
        showSheet('wb-more');
    }
}

/**
 * 줄 순서는 moreOrder(위 = 네이버에 안 보내는 일 → 아래 = 위험). 맨 아래 엄지 자리(더보기·주 버튼
 * 바로 위)는 마크업의 `닫기` 줄이라 더보기를 두 번 눌러도 닫힐 뿐이다(N-01).
 *
 * @returns {boolean} 시트 목록이 있어 채웠으면 true.
 */
export function fillMoreSheet() {
    const list = document.getElementById('wb-more-list');
    if (!list) {
        return false;
    }
    list.textContent = '';
    const primary = document.getElementById('wb-layer-primary');
    const skip = primary && !primary.hidden ? (primary.getAttribute('data-proxy-for') || '') : '';
    const byId = {};
    const items = [];
    const buttons = document.querySelectorAll<HTMLElement>('#wb-pane .wb-acts > button[id]');
    Array.prototype.forEach.call(buttons, function (orig, index) {
        if (orig.id !== skip) {
            byId[orig.id] = { orig: orig, index: index };
            items.push({ id: orig.id, disabled: !!orig.disabled, danger: isDangerButton(orig) });
        }
    });
    // 막힌 줄이 같은 이유를 되풀이하면 첫 줄에만 적고 나머지는 그 줄을 가리킨다(P2 · N-22).
    const seenWhy = {};
    moreOrder(items).forEach(function (id: string) {
        list.appendChild(moreItem(byId[id].orig, byId[id].index, seenWhy));
    });
    const name = document.getElementById('wb-layer-name');
    const who = name ? name.textContent.trim() : '';
    setText('wb-more-title', (who ? who + ' 주문 · ' : '') + '더 할 일');
    return true;
}

function isDangerButton(orig: HTMLButtonElement) {
    return !orig.disabled && /\bbtn-(outline-)?danger\b/.test(orig.className);
}

/**
 * 더 할 일 시트 줄 순서(N-01) — 0 네이버에 안 보내는 일 → 1 네이버로 보내는 일 → 2 막힌 일 →
 * 3 위험(빨강). 같은 묶음 안은 pane 순서 그대로. 순수 함수 — Node 로 돌려 본다.
 *
 * @param {Array<{id: string, disabled: boolean, danger: boolean}>} items pane 순서.
 * @returns {Array<string>} 시트에 그릴 id 순서.
 */
function moreOrder(items) {
    function rank(item: HTMLElement) {
        if (item.disabled) {
            return 2;
        }
        if (item.danger) {
            return 3;
        }
        return NAVER_SEND_IDS.indexOf(item.id) === -1 ? 0 : 1;
    }
    return items.map(function (item: HTMLElement, index: number) {
        return { id: item.id, rank: rank(item), index: index };
    }).sort(function (a, b) {
        return a.rank - b.rank || a.index - b.index;
    }).map(function (entry: HTMLElement) {
        return entry.id;
    });
}

function moreItem(orig: HTMLButtonElement, index: number, seenWhy: string) {
    const item = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'wb-more__opt';
    btn.setAttribute('data-proxy-for', orig.id);
    // 폰 이름(`data-phone-label`)이 있으면 그 말로 — 데스크톱 버튼 글자(`큐에서 빼기`)는 그대로다(N-16).
    const text = String(orig.getAttribute('data-phone-label') || '').trim() || buttonLabel(orig);
    btn.setAttribute('aria-label', text);
    if (isDangerButton(orig)) {
        btn.classList.add('wb-more__opt--danger');
    }
    const label = document.createElement('span');
    label.className = 'wb-more__label';
    label.textContent = text;
    btn.appendChild(label);
    // 결과 한 줄 — 네이버로 나가는지(N-01). 이유 줄(title)보다 먼저 읽힌다.
    // 누를 수 없는 줄에는 달지 않는다 — 흐린 줄이 `되돌릴 수 없음` 을 외치면 시트만 길고 시끄럽다(재감사 R-05).
    const sends = NAVER_SEND_IDS.indexOf(orig.id) !== -1;
    let fx = null;
    if (!orig.disabled) {
        fx = document.createElement('span');
        fx.className = sends ? 'wb-more__fx wb-more__fx--send' : 'wb-more__fx';
        fx.id = 'wb-more-fx-' + index;
        fx.textContent = sends ? MORE_FX_SEND : MORE_FX_QUIET;
        btn.appendChild(fx);
    }
    const fxRef = fx ? fx.id + ' ' : '';
    const why = moreWhy(String(orig.getAttribute('title') || '').trim(), sends);
    const repeatId = why && orig.disabled && seenWhy ? seenWhy[why] : '';
    if (repeatId) {
        btn.setAttribute('aria-describedby', fxRef + repeatId);
    } else if (why) {
        if (orig.disabled && seenWhy) {
            seenWhy[why] = 'wb-more-why-' + index;
        }
        const line = document.createElement('span');
        line.className = 'wb-more__why';
        line.id = 'wb-more-why-' + index;
        line.textContent = why;
        btn.appendChild(line);
        btn.setAttribute('aria-describedby', fxRef + line.id);
    } else if (fx) {
        btn.setAttribute('aria-describedby', fx.id);
    }
    if (orig.disabled) {
        btn.setAttribute('aria-disabled', 'true');
    }
    item.appendChild(btn);
    return item;
}

/**
 * 더 할 일 시트 이유 줄 — 네이버에 안 보내는 줄은 결과 줄(`네이버에 안 보냄`)이 이미 말한 첫 마디
 * (`네이버에(는) 아무것도 보내지 않습니다(조회만) — `)를 뗀다(재감사 R-04). 원래 버튼 title 은 그대로다
 * (데스크톱 툴팁). 순수 함수 — Node 로 돌려 본다.
 *
 * @param {string} why 원래 버튼 title.
 * @param {boolean} sends 네이버로 나가는 버튼인가.
 * @returns {string}
 */
function moreWhy(why: string, sends) {
    if (sends) {
        return why;
    }
    return why.replace(/^네이버에는? 아무것도 보내지 않습니다(\(조회만\))?\s*[—-]\s*/, '');
}
