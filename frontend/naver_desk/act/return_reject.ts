/** 반품을 거부하고, 자주 쓰는 까닭을 저장해 둔다. */
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { watchFulfillment } from '../pane/watch';

/**
 * 상용구를 입력칸에 **넣기만** 한다. 넣은 뒤 고칠 수 있어야 자유 입력이다
 * (사용자 결정 2026-08-31 — 고정 문구 강제가 아니다).
 */
export function fillRejectReason(text: string) {
    const box = document.getElementById('wb-reject-reason') as HTMLInputElement | null;
    if (!box || !text) {
        return;
    }
    box.value = text;
    box.focus();
    syncRejectEcho();
}

/** 보낼 문장을 그대로 되읽어 준다(빈 값이면 줄 자체를 내지 않는다). */
export function syncRejectEcho() {
    const box = document.getElementById('wb-reject-reason') as HTMLInputElement | null;
    const echo = document.getElementById('wb-reject-echo');
    if (!box || !echo) {
        return;
    }
    const text = String(box.value || '').trim();
    echo.textContent = text ? '보낼 문장: “' + text + '”' : '';
    echo.hidden = !text;
}

/** 지금 화면에 그려진 상용구 목록을 그대로 읽는다(마크업이 정본이다). */
function readRejectTemplates() {
    const box = document.getElementById('wb-reject-fills');
    if (!box) {
        return [];
    }
    return Array.prototype.map.call(
        box.querySelectorAll<HTMLElement>('.wb-reject-fill'),
        function (el) {
            return { label: el.dataset.label || '', text: el.dataset.text || '' };
        });
}

/**
 * 목록을 다시 그린다. 저장 응답이 정본이라 그것으로 갈아 끼운다 — 화면에서 만든
 * 목록을 그대로 두면 서버가 거른 항목(빈 문장·길이 초과)이 화면에만 남는다.
 */
function renderRejectTemplates(templates, version: string) {
    const box = document.getElementById('wb-reject-fills');
    if (!box) {
        return;
    }
    const canManage = !!box.dataset.canManage;
    Array.prototype.forEach.call(box.querySelectorAll<HTMLElement>('.wb-reject__chip'),
                                 function (el) { el.remove(); });
    (templates || []).forEach(function (item: HTMLElement) {
        const chip = document.createElement('span');
        chip.className = 'wb-reject__chip';
        const pick = document.createElement('button');
        pick.type = 'button';
        pick.className = 'btn btn-sm btn-outline-secondary wb-reject-fill';
        pick.dataset.text = item.text || '';
        pick.dataset.label = item.label || '';
        pick.textContent = item.label || '';
        chip.appendChild(pick);
        if (canManage) {
            const drop = document.createElement('button');
            drop.type = 'button';
            drop.className = 'btn btn-sm btn-link wb-reject-drop';
            drop.dataset.label = item.label || '';
            drop.title = '이 문장을 목록에서 지웁니다(모두에게 적용)';
            drop.textContent = '×';
            chip.appendChild(drop);
        }
        box.appendChild(chip);
    });
    if (version !== undefined && version !== null) {
        box.dataset.version = String(version);
    }
}

/**
 * 목록 전체를 저장한다 — 항목 단위 병합이 아니라 **통째로 덮어쓴다**(삭제를
 * 표현할 수 있는 유일한 방법이다). 버전이 어긋나면 서버가 409 로 막는다.
 */
async function postRejectTemplates(templates) {
    const box = document.getElementById('wb-reject-fills');
    const version = box ? Number(box.dataset.version || 0) : 0;
    const result = await postJson(BASE + 'reject-templates', {
        templates: templates,
        version: version
    });
    if (!result.ok) {
        window.alert(result.error);
        return false;
    }
    renderRejectTemplates(result.data && result.data.templates,
                          result.data && result.data.version);
    return true;
}

/** 지금 쓴 문장을 이름을 달아 목록에 넣는다(같은 이름이면 덮어쓴다). */
export async function saveRejectTemplate(btn: HTMLButtonElement) {
    const reason = document.getElementById('wb-reject-reason') as HTMLInputElement | null;
    const name = document.getElementById('wb-reject-name') as HTMLInputElement | null;
    const text = reason ? String(reason.value || '').trim() : '';
    const label = name ? String(name.value || '').trim() : '';
    if (!text) {
        window.alert('저장할 문장을 먼저 쓰세요.');
        return;
    }
    if (!label) {
        window.alert('이름을 넣으세요 — 버튼에 보일 짧은 말입니다(예: 제작 착수).');
        if (name) {
            name.focus();
        }
        return;
    }
    const next = readRejectTemplates().filter(function (item) {
        return item.label !== label;
    });
    next.push({ label: label, text: text });
    btn.disabled = true;
    const ok = await postRejectTemplates(next);
    btn.disabled = false;
    if (ok && name) {
        name.value = '';
    }
}

/** 목록에서 문장 하나를 뺀다 — **모두에게** 적용되므로 한 번 묻는다. */
export async function dropRejectTemplate(label: string) {
    if (!label) {
        return;
    }
    const next = readRejectTemplates().filter(function (item) {
        return item.label !== label;
    });
    if (!next.length) {
        window.alert('마지막 문장은 지울 수 없습니다 — 목록이 비면 기본 문장이 다시 보입니다.');
        return;
    }
    if (!window.confirm('“' + label + '” 문장을 목록에서 지웁니다.\n\n모든 담당자 화면에서 사라집니다.')) {
        return;
    }
    await postRejectTemplates(next);
}

/**
 * 반품 거부 — **고객이 낸 요청**을 되돌려보낸다. 접수와 다른 라우트다.
 *
 * 사유는 코드가 아니라 문장이고 **구매자에게 그대로 간다**. 빈 문장은 여기서 막고
 * 서버가 한 번 더 막는다(빈 요청으로 불가역 API 를 때리지 않는다).
 */
export async function submitReturnReject(btn: HTMLButtonElement) {
    const id = safeId(btn.dataset.linkId);
    if (!id) {
        return;
    }
    const box = document.getElementById('wb-reject-reason') as HTMLInputElement | null;
    const text = box ? String(box.value || '').trim() : '';
    if (!text) {
        window.alert('거부 사유 문장을 입력하세요 — 구매자에게 그대로 전달됩니다.');
        if (box) {
            box.focus();
        }
        return;
    }
    btn.disabled = true;
    const result = await postJson(BASE + id + '/return-reject', { reason: text });
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return;
    }
    watchFulfillment(id, result.data && result.data.rev, '반품 거부',
                     result.data && result.data.err_at,
                     result.data && result.data.sync_at);
    await hideModal(document.getElementById('wb-modal-return-reject'));
}
