/** 반품을 거부하고, 자주 쓰는 까닭을 저장해 둔다. */
import { safeId } from '../lib/dom';
import { hideModal } from '../lib/modals';
import { BASE, postJson } from '../lib/net';
import { watchFulfillment, type Queued } from '../pane/watch';

/** 자주 쓰는 거부 까닭 하나. */
interface RejectTemplate {
    label: string;
    text: string;
}

/** 자주 쓰는 까닭을 칸에 넣는다. 넣은 뒤 고칠 수 있다. */
export function fillRejectReason(text: string) {
    const box = document.getElementById('wb-reject-reason') as HTMLInputElement | null;
    if (!box || !text) {
        return;
    }
    box.value = text;
    box.focus();
    syncRejectEcho();
}

/** 손님에게 갈 말을 그대로 보여 준다. 비었으면 줄을 숨긴다. */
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

/** 지금 화면에 있는 까닭 목록. */
function readRejectTemplates(): RejectTemplate[] {
    const box = document.getElementById('wb-reject-fills');
    if (!box) {
        return [];
    }
    return Array.from(
        box.querySelectorAll<HTMLElement>('.wb-reject-fill'),
        function (el) {
            return { label: el.dataset.label || '', text: el.dataset.text || '' };
        });
}

/** 저장하고 받은 목록으로 다시 그린다. 서버가 거른 것이 화면에만 남지 않게 한다. */
function renderRejectTemplates(templates: RejectTemplate[] | undefined, version: number | string | null | undefined) {
    const box = document.getElementById('wb-reject-fills');
    if (!box) {
        return;
    }
    const canManage = !!box.dataset.canManage;
    box.querySelectorAll<HTMLElement>('.wb-reject__chip').forEach(function (el) { el.remove(); });
    (templates || []).forEach(function (item) {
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

/** 목록을 통째로 저장한다. 그사이 다른 사람이 고쳤으면 서버가 막는다. */
async function postRejectTemplates(templates: RejectTemplate[]) {
    const box = document.getElementById('wb-reject-fills');
    const version = box ? Number(box.dataset.version || 0) : 0;
    const result = await postJson<{ templates?: RejectTemplate[]; version?: number }>(BASE + 'reject-templates', {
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

/** 지금 쓴 말을 이름을 붙여 목록에 넣는다. 같은 이름이 있으면 바꾼다. */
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

/** 목록에서 하나를 지운다. 모든 직원의 화면에서 사라지므로 한 번 묻는다. */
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

/** 손님이 낸 반품을 거부한다. 적은 말이 손님에게 그대로 가므로 비어 있으면 보내지 않는다. */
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
    const result = await postJson<Queued>(BASE + id + '/return-reject', { reason: text });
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
