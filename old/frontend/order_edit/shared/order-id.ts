/** 지금 주문서의 번호와 초안 여부를 맡는다. */
import { ask } from '../../shell/hub';
import { erpSetStatus } from './notice';
import { freeStartHidden } from './start-hidden';
import { erpBoolConfirmed } from './words';

interface DraftAnswer {
    success?: boolean;
    message?: string;
    order_id?: number;
    mutation_version?: number;
}

/** 기록만 남긴 요청의 답. 주문이 몇 번에서 몇 번으로 바뀌었는지 적혀 있다. */
interface VersionStep {
    base_mutation_version?: number | null;
    mutation_version?: number | null;
}

/** 주문 번호. 화면에 적힌 값(`syncErpOrderGlobalsFromDom`)과 새로 만든 초안의 번호로 바뀐다. */
export let ORDER_ID = parseInt(String(window.ORDER_ID || "0"), 10) || 0;

export let ERP_ORDER_ENABLED =
    typeof window.ERP_ORDER_ENABLED !== "undefined"
        ? erpBoolConfirmed(window.ERP_ORDER_ENABLED)
        : false;

export function erpGetDraftEndpoint(): string {
    return window.__ERP_DRAFT_ENDPOINT || "/api/orders/erp/draft";
}

export function erpGetDraftRequestToken(): string {
    if (!window.__ERP_DRAFT_REQUEST_TOKEN) {
        if (window.crypto && typeof window.crypto.randomUUID === "function") {
            window.__ERP_DRAFT_REQUEST_TOKEN = window.crypto.randomUUID(); // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        } else {
            window.__ERP_DRAFT_REQUEST_TOKEN = String(Date.now()) + "-" + String(Math.random()).slice(2); // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
        }
    }
    return window.__ERP_DRAFT_REQUEST_TOKEN;
}

export function erpSetDraftBanner(orderId: number): void {
    const banner = document.getElementById("erp-draft-banner");
    const idEl = document.getElementById("erp-draft-order-id");
    const link = document.querySelector<HTMLAnchorElement>("#erp-draft-edit-link");
    if (idEl) idEl.textContent = String(orderId || "-");
    if (link && orderId) {
        link.href = "/edit/" + orderId;
        freeStartHidden(link);
        link.style.display = "";
    }
    if (banner) {
        freeStartHidden(banner);
        banner.style.display = orderId ? "" : "none";
    }
}

export function erpSetOrderId(newId: number | string | null | undefined): void {
    try {
        const oldOrderId = ORDER_ID;
        ORDER_ID = parseInt(String(newId || "0"), 10) || 0;
        if (oldOrderId !== ORDER_ID) {
            const fileInput = document.querySelector<HTMLInputElement>("#erp-attachments-input");
            if (fileInput) {
                fileInput.value = "";
            }
        }
    } catch (e) {
        // 고른 파일을 비우지 못해도 바뀐 번호는 화면에 적는다.
    }

    const host =
        document.querySelector(".card[data-erp-order-id]") ||
        document.querySelector("[data-erp-order-id]");
    if (host) {
        host.setAttribute("data-erp-order-id", String(ORDER_ID));
    }
    erpSetDraftBanner(ORDER_ID);
}

export async function erpEnsureDraftOrderId(): Promise<number> {
    if (!ERP_ORDER_ENABLED) return 0;
    if (!isErpOrderDraftMode()) return ORDER_ID || 0;
    if (ORDER_ID && ORDER_ID > 0) return ORDER_ID;

    const res = await fetch(erpGetDraftEndpoint(), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft_token: erpGetDraftRequestToken() }),
    });
    const data: DraftAnswer | null = await res.json();
    if (!data || !data.success) {
        throw new Error(
            data && data.message ? data.message : "Draft 생성 실패 (HTTP " + res.status + ")"
        );
    }
    erpSetOrderId(data.order_id);
    // 이 화면이 본 초안의 번호를 적어 두면 첫 저장부터 그사이 남이 고쳤는지 가려낸다.
    if (typeof data.mutation_version === 'number') {
        window.__erpLastMutationVersion = data.mutation_version; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    }

    if (!window.__erpDraftUnloadBound) {
        window.__erpDraftUnloadBound = true; // noqa: FOMS1 — 옛 스크립트와 두 번 걸지 않으려고 함께 보는 표시
        window.addEventListener("beforeunload", function (e) {
            if (isErpOrderDraftMode() && ORDER_ID && ORDER_ID > 0) {
                e.preventDefault();
                e.returnValue =
                    "작성 중인 주문이 저장되지 않았습니다. 페이지를 떠나시겠습니까?";
            }
        });
    }

    return ORDER_ID;
}

export async function erpRequireOrderIdOrWarn(contextText?: string): Promise<number> {
    const prefix = contextText || "";
    try {
        const id = await erpEnsureDraftOrderId();
        if (!id) {
            erpSetStatus(prefix + " 주문번호 생성 실패", true);
            return 0;
        }
        return id;
    } catch (e) {
        console.error(e);
        erpSetStatus(prefix + " " + String((e as Partial<Error> | null)?.message || e), true);
        return 0;
    }
}

export function erpResolveCurrentOrderId(): number {
    const targetId = parseInt(String(ORDER_ID || '0'), 10) || 0;
    if (targetId > 0) return targetId;

    const cardEl =
        document.querySelector<HTMLElement>('.card[data-erp-order-id]') ||
        document.querySelector<HTMLElement>('.card[data-order-id]');
    if (!cardEl) return 0;

    const idVal = cardEl.dataset.erpOrderId || cardEl.dataset.orderId || '0';
    return parseInt(String(idVal), 10) || 0;
}

export function erpIsDraftBackedOrder(): boolean {
    const metaDraft = window.__erpLastStructuredData &&
        window.__erpLastStructuredData.meta &&
        window.__erpLastStructuredData.meta.draft === true;
    return isErpOrderDraftMode() || !!metaDraft;
}

export function erpCanUsePersistedOrderAction(actionText?: string): boolean {
    if (!ERP_ORDER_ENABLED) return false;
    const targetId = erpResolveCurrentOrderId();
    if (targetId > 0 && !erpIsDraftBackedOrder()) return true;

    const label = actionText || '이 작업은';
    const message = `${label} 주문 저장 후 사용할 수 있습니다.`;
    erpSetStatus(message, true);
    alert(message);
    return false;
}

/** 주문 번호와 초안 여부가 적힌 요소. 화면을 통째로 열든 본문만 갈아 끼우든 여기서 읽는다. */
export function getErpOrderConfigElement(): HTMLElement | null {
    return (
        document.getElementById("erp-order-config") ||
        document.querySelector<HTMLElement>("#main-content #erp-order-config") ||
        document.querySelector<HTMLElement>("[data-erp-order-enabled]")
    );
}

function setErpOrderEnabled(nextEnabled: boolean): void {
    ERP_ORDER_ENABLED = !!nextEnabled;
    window.ERP_ORDER_ENABLED = ERP_ORDER_ENABLED; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
}

export function isErpOrderDraftMode(): boolean {
    return !!window.__ERP_ORDER_DRAFT_MODE;
}

export function setErpOrderDraftMode(nextDraftMode: boolean): void {
    const next = !!nextDraftMode;
    window.__ERP_ORDER_DRAFT_MODE = next; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
}

export function syncErpOrderGlobalsFromDom(): boolean {
    const config = getErpOrderConfigElement();
    if (!config) {
        return false;
    }
    const hostCard =
        config.closest(".card[data-order-id]") ||
        document.querySelector("#main-content .card[data-order-id]") ||
        document.querySelector(".card[data-order-id]");
    const orderIdRaw =
        config.getAttribute("data-order-id") ||
        config.getAttribute("data-erp-order-id") ||
        (hostCard ? hostCard.getAttribute("data-order-id") : "0");
    const enabledRaw =
        config.getAttribute("data-erp-order-enabled") ||
        (hostCard ? hostCard.getAttribute("data-erp-order-enabled") : null);
    const directUploadRaw = config.getAttribute("data-use-direct-upload");
    const draftModeRaw = config.getAttribute("data-erp-order-draft-mode");
    const oid = parseInt(String(orderIdRaw || "0"), 10) || 0;

    if (enabledRaw === "true" || enabledRaw === "false") {
        setErpOrderEnabled(enabledRaw === "true");
    }
    if (directUploadRaw === "true" || directUploadRaw === "false") {
        window.USE_DIRECT_UPLOAD = directUploadRaw === "true"; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    }
    if (draftModeRaw === "true" || draftModeRaw === "false") {
        setErpOrderDraftMode(draftModeRaw === "true");
    }

    ORDER_ID = oid;
    window.ORDER_ID = ORDER_ID; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    return true;
}

/**
 * 푸시와 AS 도면 확인은 이 폼에 없는 기록만 적으면서 주문 번호를 올린다. 올리기 앞 번호가 이 화면이 본 번호면 새 번호를 이어받는다 — 안 그러면
 * 혼자 쓰는데도 저장할 때 '다른 사용자가 먼저 수정했습니다'라고 묻는다. 다르면 그사이 남이 고친 것이라 그대로 두어 묻게 한다.
 * 기다리는 동안 다른 주문을 열었으면 그 주문의 번호가 아니다.
 */
export function erpFollowRecordVersion(orderId: number | string, data: VersionStep): void {
    if (Number(orderId) !== ORDER_ID) return;
    const [from, to] = [data.base_mutation_version, data.mutation_version];
    if (typeof from !== 'number' || typeof to !== 'number') return;
    if (window.__erpLastMutationVersion === from) window.__erpLastMutationVersion = to; // noqa: FOMS1 — 옛 스크립트도 이 값을 읽고 고친다
    ask<{ followRecordVersion?: (from: number, to: number) => void }>("fomsErpAutosave")?.followRecordVersion?.(from, to);
}

/** 옛 스크립트는 `window.ORDER_ID` 로 번호를 읽고 바꾼다. 값만 걸면 번호가 바뀔 때 어긋나므로 같은 변수를 보게 한다. */
export function offerOrderId(): void {
    Object.defineProperty(window, "ORDER_ID", {
        configurable: true,
        enumerable: true,
        get: () => ORDER_ID,
        set: (next: number) => {
            ORDER_ID = next;
        },
    });
}
