/** 줄을 눌러 옆 창을 열고, 창에서 바뀐 것을 줄에도 옮긴다. */
import { pushPaneState, withFindParam } from '../lib/address';
import { isPhone, safeId } from '../lib/dom';
import { syncBulk } from './picks';
import { loadPane } from '../pane/load';
import { setPaneOfflist } from '../pane/offlist';
import { layerOpen, layerPopAction, leaveLayer, openLayer, paneSelected, revealPaneOnPhone } from '../phone/layer';

/**
 * 체크박스 클릭은 **행 열기가 아니다**(계약 §4.2).
 *
 * 체크박스가 앵커 안에 있어서 그냥 return 하면 앵커 기본 이동이 나간다. 그렇다고
 * `preventDefault()` 만 부르면 브라우저에 따라(활성화 대상이 체크박스인 구현) 체크
 * 토글까지 되돌려진다. 그래서 **원하는 최종 상태를 기억해 두고** 기본 동작이 끝난
 * 다음 태스크에서 우리가 확정한다 — 어느 구현에서든 같은 결과가 된다.
 */
export function onPickClick(event, box) {
    const want = box.checked;
    event.preventDefault();
    window.setTimeout(function () {
        if (box.checked !== want) {
            box.checked = want;
        }
        syncBulk();
    }, 0);
}

export function onRowClick(event, row) {
    const id = safeId(row.dataset.linkId);
    // data-link-id 가 없는 줄은 평범한 링크다(이력 표 — 절대 규칙 3).
    if (!id || event.defaultPrevented) {
        return;
    }
    // 새 탭·새 창으로 여는 조작은 존중한다.
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
        return;
    }
    if (!document.getElementById('wb-pane')) {
        return;
    }
    event.preventDefault();
    if (row.getAttribute('aria-current') === 'true') {
        // 폰: 닫아 둔 층의 그 집을 다시 누르면 층만 다시 연다(pane 은 이미 그 집이다).
        if (isPhone() && !layerOpen() && paneSelected()) {
            pushPaneState(id, row.href, true);
            openLayer();
        }
        return;
    }
    markCurrent(row);
    const href = withFindParam(row.href);
    setPaneOfflist(false);   // 왼쪽 목록의 행을 눌러 연 집이다.
    loadPane(id, href).then(function (ok) {
        if (ok) {
            // 폰은 층 기록(wbLayer)으로 쌓는다 — 뒤로 가기가 이 기록을 걷어 내며 층을 닫는다.
            pushPaneState(id, href, isPhone());
            revealPaneOnPhone();
        }
    });
}

export function onPopState(event) {
    const state = event.state;
    const id = state ? safeId(state.wbLinkId) : '';
    // 폰: 우리 기록이면 층을 열거나 닫기만 한다 — 목록 기록으로 돌아올 때 페이지를 다시 받지 않는다.
    if (isPhone()) {
        const action = layerPopAction(state);
        if (action === 'close') {
            if (layerOpen()) {
                leaveLayer();
            }
            return;
        }
        if (action === 'open') {
            const layerRow = document.querySelector('a.wb-row[data-link-id="' + id + '"]');
            if (layerRow) {
                markCurrent(layerRow);
            }
            loadPane(id, window.location.href).then(function (ok) {
                if (ok) {
                    openLayer();
                }
            });
            return;
        }
    }
    if (!id) {
        // 우리가 만들지 않은 항목(또는 선택이 없던 첫 화면)이다. 주소는 이미 바뀌었으니
        // 그 주소를 그대로 다시 받는다.
        window.location.reload();
        return;
    }
    const row = document.querySelector('a.wb-row[data-link-id="' + id + '"]');
    if (row) {
        markCurrent(row);
    }
    loadPane(id, window.location.href);
}

/**
 * pane 프래그먼트가 실어 온 줄 표시값 3종을 읽는다.
 *
 * 판정은 서버 `_row_view` 한 벌이 한다 — 여기서는 값을 옮기기만 한다. 선택된 집이 없는
 * pane 은 세 속성을 아예 안 내므로 kind 가 빈 문자열이 되고, 호출자는 거기서 멈춘다.
 */
function readRowView(pane) {
    return {
        kind: pane.getAttribute('data-row-kind') || '',
        can: pane.getAttribute('data-row-can') || '',
        badges: safeBadgeList(pane.getAttribute('data-row-badges')),
        linkIds: String(pane.getAttribute('data-row-link-ids') || '').split(',').filter(Boolean)
    };
}

/**
 * data-row-badges 를 배지 배열로 읽는다(못 읽으면 null).
 *
 * null 과 빈 배열은 뜻이 다르다 — null 은 "서버가 안 실어 보냈다"라 배지를 건드리지
 * 않고, 빈 배열은 "이 줄에는 배지가 없다"라 전부 지운다. 둘을 섞으면 옛 배지가
 * 남거나 멀쩡한 배지가 통째로 사라진다.
 */
function safeBadgeList(raw) {
    const text = String(raw || '').trim();
    if (!text) {
        return null;
    }
    try {
        const parsed = JSON.parse(text);
        return Array.isArray(parsed) ? parsed : null;
    } catch (err) {
        return null;
    }
}

/**
 * 줄 배열에서 pane 이 연 집과 같은 줄 하나를 고른다(없으면 null).
 *
 * 목록 줄의 data-link-id 는 **화면 모집단** 안 최대금액 링크이고 pane 의 집은 주문번호
 * 전체에서 뽑은 것이라 두 값이 갈릴 수 있다. data-link-id 로 곧장 찾으면 못 찾는 집이
 * 생긴다 — 그래서 링크 포함으로 본다. 집 동일성 판정은 이 함수 하나뿐이다.
 */
function pickRowForView(rows, linkIds) {
    for (let index = 0; index < rows.length; index += 1) {
        const id = rows[index].getAttribute('data-link-id') || '';
        if (id && linkIds.indexOf(id) !== -1) {
            return rows[index];
        }
    }
    return null;
}

/**
 * 줄 하나에 pane 이 준 표시값을 입힌다 — 라벨·색띠, 그리고 배지 띠.
 *
 * 조건은 하나도 안 든다. 배지의 순서·글자·색은 서버 `_row_badges` 가 정해 실어 보내고
 * 여기서는 그 목록대로 다시 그리기만 한다 — 규칙을 JS 가 다시 쓰기 시작하면 술어가
 * 두 벌이 된다(paneOfflist 가 남긴 규율과 같다). 체크박스는 그대로 둔다: 벌크 선택은
 * 목록 모집단의 축이라 pane 이 답을 들고 있지 않다.
 *
 * 갈래 이름 목록도 여기에 적지 않는다. 옛 클래스는 줄이 들고 있던 data-row-kind 로만
 * 지우므로 서버가 갈래를 늘려도 이 파일은 안 고친다.
 */
function applyRowView(row, view) {
    if (!view.kind) {
        return;
    }
    const can = row.querySelector('.wb-can');
    const old = row.getAttribute('data-row-kind') || '';
    if (old) {
        row.classList.remove('wb-row--' + old);
        if (can) {
            can.classList.remove('wb-can--' + old);
        }
    }
    row.classList.add('wb-row--' + view.kind);
    row.setAttribute('data-row-kind', view.kind);
    if (can) {
        can.classList.add('wb-can--' + view.kind);
        can.textContent = view.can;
    }
    applyRowBadges(row, view.badges);
}

/**
 * 줄의 배지 띠를 서버가 준 목록으로 다시 그린다.
 *
 * 배지는 라벨 span 앞에 순서대로 산다 — 라벨을 지우거나 뒤로 밀면 줄 끝의 글자가
 * 사라진다. 글자는 textContent 로만 넣는다(서버 값이라도 innerHTML 로 붙이지 않는다).
 */
function applyRowBadges(row, badges) {
    if (!badges) {
        return;
    }
    const strip = row.querySelector('.wb-row__line3');
    if (!strip) {
        return;
    }
    const old = strip.querySelectorAll('.badge');
    for (let i = 0; i < old.length; i += 1) {
        old[i].parentNode.removeChild(old[i]);
    }
    const anchor = strip.querySelector('.wb-can');
    for (let j = 0; j < badges.length; j += 1) {
        const span = document.createElement('span');
        span.className = 'badge ' + String(badges[j].cls || '');
        span.textContent = String(badges[j].text || '');
        strip.insertBefore(span, anchor);
    }
}

/**
 * 갈아 끼운 pane 이 실어 온 값으로 왼쪽 줄 하나를 맞춘다.
 *
 * 줄을 눌러 pane 만 받는 순간에만 필요하다. 발주확인·발송처리·다시 읽기 뒤에는
 * softRefresh 가 목록 루트째 갈아 끼워 서버가 줄을 다시 그리므로, 그 경로에서 또
 * 덮지 않는다. 목록 밖 집을 연 경우는 맞출 줄이 없으니 조용히 아무 일도 안 한다.
 */
export function syncRowFromPane(pane) {
    const view = readRowView(pane);
    if (!view.kind) {
        return;
    }
    const rows = Array.prototype.slice.call(document.querySelectorAll('a.wb-row'));
    const row = pickRowForView(rows, view.linkIds);
    if (row) {
        applyRowView(row, view);
    }
}

export function markCurrent(row) {
    document.querySelectorAll('.wb-row[aria-current]').forEach(function (el) {
        if (el !== row) {
            el.removeAttribute('aria-current');
        }
    });
    if (row) {
        row.setAttribute('aria-current', 'true');
    }
}
