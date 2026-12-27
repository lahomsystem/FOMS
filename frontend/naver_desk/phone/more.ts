/** 그 밖의 일을 모아 둔 더 보기 시트. */
import { setText } from '../lib/dom';
import { NAVER_SEND_IDS } from './ask';
import { buttonLabel } from './primary';
import { showSheet } from './sheets';

/** 줄마다 붙는 글. 네이버로 나가는 일인지 알린다. */
const MORE_FX_SEND = '네이버로 보냄 · 되돌릴 수 없음';
const MORE_FX_QUIET = '네이버에 안 보냄';

/** 그 밖의 일을 연다. 옆 창을 받는 동안에는 이름과 줄이 앞 집의 것이라 열지 않는다. */
export function openMoreSheet() {
    const opener = document.getElementById('wb-more-open');
    if (opener && opener.getAttribute('aria-disabled') === 'true') {
        return;
    }
    if (fillMoreSheet()) {
        showSheet('wb-more');
    }
}

interface MoreRow {
    id: string;
    disabled: boolean;
    danger: boolean;
}

/** 못 누르는 까닭을 처음 적은 줄. 같은 까닭이면 다시 적지 않고 그 줄을 가리킨다. */
type SeenWhy = Record<string, string>;

/** 아래 막대에 올린 단추를 뺀 나머지를 지금 옆 창에서 다시 만든다. 채웠으면 참이다. */
export function fillMoreSheet(): boolean {
    const list = document.getElementById('wb-more-list');
    if (!list) {
        return false;
    }
    list.textContent = '';
    const primary = document.getElementById('wb-layer-primary');
    const skip = primary && !primary.hidden ? (primary.getAttribute('data-proxy-for') || '') : '';
    const byId: Record<string, { orig: HTMLButtonElement; index: number }> = {};
    const items: MoreRow[] = [];
    const seenWhy: SeenWhy = {};
    document.querySelectorAll<HTMLButtonElement>('#wb-pane .wb-acts > button[id]').forEach(function (orig, index) {
        if (orig.id !== skip) {
            byId[orig.id] = { orig: orig, index: index };
            items.push({ id: orig.id, disabled: !!orig.disabled, danger: isDangerButton(orig) });
        }
    });
    moreOrder(items).forEach(function (id) {
        const row = byId[id];
        if (row) {
            list.appendChild(moreItem(row.orig, row.index, seenWhy));
        }
    });
    const name = document.getElementById('wb-layer-name');
    const who = name ? (name.textContent as string).trim() : '';
    setText('wb-more-title', (who ? who + ' 주문 · ' : '') + '더 할 일');
    return true;
}

function isDangerButton(orig: HTMLButtonElement) {
    return !orig.disabled && /\bbtn-(outline-)?danger\b/.test(orig.className);
}

/** 네이버로 나가지 않는 일, 나가는 일, 못 누르는 일, 빨간 일의 차례로 놓는다. 같은 묶음 안은 옆 창의 차례를 따른다. */
function moreOrder(items: MoreRow[]): string[] {
    function rank(item: MoreRow): number {
        if (item.disabled) {
            return 2;
        }
        if (item.danger) {
            return 3;
        }
        return NAVER_SEND_IDS.indexOf(item.id) === -1 ? 0 : 1;
    }
    return items.map(function (item, index) {
        return { id: item.id, rank: rank(item), index: index };
    }).sort(function (a, b) {
        return a.rank - b.rank || a.index - b.index;
    }).map(function (entry) {
        return entry.id;
    });
}

function moreItem(orig: HTMLButtonElement, index: number, seenWhy: SeenWhy): HTMLLIElement {
    const item = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'wb-more__opt';
    btn.setAttribute('data-proxy-for', orig.id);
    // 폰에서 쓰는 이름이 따로 있으면 그것으로 적는다.
    const text = String(orig.getAttribute('data-phone-label') || '').trim() || buttonLabel(orig);
    btn.setAttribute('aria-label', text);
    if (isDangerButton(orig)) {
        btn.classList.add('wb-more__opt--danger');
    }
    addLine(btn, 'wb-more__label', '', text);
    const sends = NAVER_SEND_IDS.indexOf(orig.id) !== -1;
    // 못 누르는 줄에는 네이버로 나가는지 적지 않는다.
    const fx = orig.disabled ? null : addLine(btn, sends ? 'wb-more__fx wb-more__fx--send' : 'wb-more__fx',
        'wb-more-fx-' + index, sends ? MORE_FX_SEND : MORE_FX_QUIET);
    const why = moreWhy(String(orig.getAttribute('title') || '').trim(), sends);
    const whyId = why ? whyLine(btn, why, index, orig.disabled ? seenWhy : null) : '';
    const described = [fx ? fx.id : '', whyId].filter(Boolean).join(' ');
    if (described) {
        btn.setAttribute('aria-describedby', described);
    }
    if (orig.disabled) {
        btn.setAttribute('aria-disabled', 'true');
    }
    item.appendChild(btn);
    return item;
}

function addLine(btn: HTMLElement, className: string, id: string, text: string): HTMLSpanElement {
    const line = document.createElement('span');
    line.className = className;
    if (id) {
        line.id = id;
    }
    line.textContent = text;
    btn.appendChild(line);
    return line;
}

/** 까닭을 적고 그 줄의 이름을 돌려준다. 못 누르는 까닭이 앞 줄과 같으면 다시 적지 않고 앞 줄을 가리킨다. */
function whyLine(btn: HTMLElement, why: string, index: number, seenWhy: SeenWhy | null): string {
    const repeated = seenWhy && seenWhy[why];
    if (repeated) {
        return repeated;
    }
    const line = addLine(btn, 'wb-more__why', 'wb-more-why-' + index, why);
    if (seenWhy) {
        seenWhy[why] = line.id;
    }
    return line.id;
}

/** 네이버에 안 보낸다는 말은 앞 줄에 이미 적었으니 까닭에서 뺀다. */
function moreWhy(why: string, sends: boolean): string {
    if (sends) {
        return why;
    }
    return why.replace(/^네이버에는? 아무것도 보내지 않습니다(\(조회만\))?\s*[—-]\s*/, '');
}
