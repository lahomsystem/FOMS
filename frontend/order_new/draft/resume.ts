/** 쓰다 만 주문을 이어서 쓰게 한다. */
import { ask } from '../../shell/hub';

/** 목록 API 의 한 행. */
interface Draft {
  draft_key: string;
  customer_name?: string;
  address?: string;
  step?: string | number;
  updated_label?: string;
  expires_in_days?: number;
  has_send_history?: boolean;
}

interface Bar {
  root: HTMLElement;
  bar: HTMLElement;
  sheet: HTMLElement;
  count: Element;
}

type ResumeRoot = HTMLElement & { fomsDraftResumeBound?: boolean };

const LIST_URL = "/api/erp/order-draft/list";
const DELETE_URL = "/api/erp/order-draft";
const MAX_STEP = 4;

/** 글자를 붙인 요소를 만든다. 고객 이름이 그대로 들어오므로 innerHTML 을 쓰지 않는다. */
function el<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text) {
    node.appendChild(document.createTextNode(text));
  }
  return node;
}

/**
 * 실패는 눈에 띄는 alert 으로 알린다. 화면 알림 띠의 모양은 주문 대시보드에 실리지 않아 안 보이고,
 * 지우기는 되돌릴 수 없어 못 보고 지나가면 안 된다. 성공은 줄이 사라지는 것으로 안다.
 */
function notify(message: string): void {
  window.alert(message);
}

/** 지우기 전에 묻는 글. 옆줄을 잘못 지우지 않게 고객 이름을 넣는다. */
function confirmText(draft: Draft): string {
  let text =
    "\u201c" + draftName(draft) + "\u201d 작성 중인 주문을 지웁니다.\n\n" +
    "지우면 되돌릴 수 없습니다. 올려둔 사진도 함께 사라집니다.";
  if (draft.has_send_history) {
    text += "\n\n이 초안은 고객에게 이미 발송이 나갔습니다.";
  }
  return text;
}

/** 이름이 비어 있으면 쓰는 글까지 한 곳에서 만든다. */
function draftName(draft: Draft): string {
  return draft.customer_name || "이름 아직 없음";
}

/** 남은 초안 수로 띠 글을 다시 쓴다. 하나도 없으면 띠를 접는다. */
function syncCount(ctx: Bar): void {
  const left = ctx.sheet.children.length;
  if (!left) {
    ctx.sheet.hidden = true;
    ctx.bar.setAttribute("aria-expanded", "false");
    ctx.count.textContent = "";
    ctx.root.hidden = true;
    return;
  }
  ctx.count.textContent = "작성 중인 주문 " + left + "건";
}

/** 서버가 안 지웠거나 요청이 실패했다. 단추를 되돌려 다시 누를 수 있게 한다. */
function deleteFailed(btn: HTMLButtonElement): void {
  btn.disabled = false;
  btn.removeAttribute("aria-busy");
  notify("지우지 못했습니다. 잠시 뒤 다시 해 주세요.");
}

/**
 * 서버가 이미 지운 뒤의 화면 정리. 여기서 실패해도 "지우지 못했습니다"라고 말하지 않는다.
 * 띠가 통째로 갈린 뒤에 답이 오면 떨어져 나간 옛 띠는 건드리지 않는다(새 띠가 목록을 다시 받는다).
 */
function dropRow(ctx: Bar, draft: Draft, item: HTMLElement): void {
  ask<(key: string) => void>('fomsOfflineForget')?.("order-draft:" + draft.draft_key);
  try {
    if (ctx.root && ctx.root.isConnected !== false) {
      ctx.sheet.removeChild(item);
      syncCount(ctx);
    }
  } catch (domError) {
    /* 화면 정리 실패는 지우기 결과를 뒤집지 않는다 */
  }
}

/** 초안 하나를 지운다. 목록을 다시 부르면 줄이 겹치므로 그 줄만 덜어 낸다. */
function deleteDraft(ctx: Bar, draft: Draft, item: HTMLElement, btn: HTMLButtonElement): void {
  if (btn.disabled) {
    return;
  }
  if (!window.confirm(confirmText(draft))) {
    return;
  }
  // 잇달아 눌러도 지우기 요청이 두 번 나가지 않게 요청 전에 잠근다.
  btn.disabled = true;
  btn.setAttribute("aria-busy", "true");
  // CSRF 토큰은 틀의 fetch 감싸개가 저절로 붙인다(직접 넣지 않는다).
  fetch(DELETE_URL + "?key=" + encodeURIComponent(draft.draft_key), {
    method: "DELETE",
    credentials: "same-origin"
  })
    .then(function (res) {
      return res.json();
    })
    .then(
      function (data: { success?: boolean } | null) {
        if (!data || data.success !== true) {
          deleteFailed(btn);
          return;
        }
        dropRow(ctx, draft, item);
      },
      function () {
        // 요청 자체가 실패했다(연결 끊김 · JSON 이 아닌 답).
        deleteFailed(btn);
      }
    );
}

function rowStep(draft: Draft): number {
  const step = parseInt(String(draft.step), 10);
  if (isNaN(step) || step < 1) {
    return 1;
  }
  return step > MAX_STEP ? MAX_STEP : step;
}

function rowHead(draft: Draft): HTMLElement {
  const head = el("span", "foms-draft-resume__row-head");
  head.appendChild(el("span", "foms-draft-resume__name", draftName(draft)));
  if (draft.has_send_history) {
    // 안내는 나갔는데 주문은 아직 없는 초안을 눈에 띄게 한다.
    head.appendChild(el("span", "foms-draft-resume__badge", "발송함 · 등록 전"));
  }
  return head;
}

function rowMeta(draft: Draft, step: number): HTMLElement {
  const parts = ["단계 " + step + "/" + MAX_STEP];
  if (draft.updated_label) {
    parts.push(draft.updated_label + " 저장");
  }
  if (typeof draft.expires_in_days === "number") {
    parts.push(
      draft.expires_in_days > 0 ? "만료까지 " + draft.expires_in_days + "일" : "오늘 만료"
    );
  }
  return el("span", "foms-draft-resume__meta", parts.join(" · "));
}

function deleteButton(ctx: Bar, draft: Draft, item: HTMLElement): HTMLButtonElement {
  const del = el("button", "foms-draft-resume__delete", "\u2715");
  del.type = "button";
  del.setAttribute("aria-label", draftName(draft) + " 작성 중인 주문 지우기");
  del.setAttribute("title", "지우기");
  del.addEventListener("click", function (ev) {
    // 이어쓰기 링크로 새거나 띠가 여닫히지 않게 둘 다 막는다.
    if (ev && ev.preventDefault) {
      ev.preventDefault();
    }
    if (ev && ev.stopPropagation) {
      ev.stopPropagation();
    }
    deleteDraft(ctx, draft, item, del);
  });
  return del;
}

/** 초안 하나를 한 줄로 그린다. 줄 전체가 링크라 지우기 단추는 링크 밖에 나란히 둔다. */
function renderRow(ctx: Bar, draft: Draft): HTMLElement {
  const step = rowStep(draft);
  const row = el("a", "foms-draft-resume__row");
  row.href =
    "/add?key=" + encodeURIComponent(draft.draft_key) + "&wizard=1&step=" + step;

  row.appendChild(rowHead(draft));
  row.appendChild(rowMeta(draft, step));
  if (draft.address) {
    row.appendChild(el("span", "foms-draft-resume__address", draft.address));
  }

  const item = el("div", "foms-draft-resume__item");
  item.setAttribute("data-draft-key", draft.draft_key || "");
  item.appendChild(row);
  if (draft.draft_key) {
    item.appendChild(deleteButton(ctx, draft, item));
  }
  return item;
}

/**
 * 접힌 목록의 줄을 채우고 건수를 맞춘다. 띠와 건수는 서버가 첫 화면에 그려 둔다(띠가 늦게 나오면
 * 달력과 카드가 손가락 밑에서 밀린다). 서버 건수와 목록이 어긋나면 목록을 따른다.
 */
function render(ctx: Bar, drafts: Draft[]): void {
  drafts.forEach(function (draft) {
    ctx.sheet.appendChild(renderRow(ctx, draft));
  });
  syncCount(ctx);
  if (drafts.length) {
    ctx.root.hidden = false;
  }
}

/** 여닫기 단추를 붙이고 목록을 부른다. 권한이 없거나 연결이 안 되면 조용히 물러난다(첫 화면을 막지 않는다). */
function init(): void {
  const root: ResumeRoot | null = document.getElementById("foms-draft-resume");
  if (!root || root.fomsDraftResumeBound) {
    return;
  }
  // 화면을 갈아 끼우면 띠가 새 요소라 다시 채워야 하고, 같은 요소를 두 번 채우면 목록이 겹친다.
  root.fomsDraftResumeBound = true;
  const bar = root.querySelector<HTMLElement>("#foms-draft-resume-bar");
  const sheet = root.querySelector<HTMLElement>("#foms-draft-resume-sheet");
  const count = root.querySelector(".foms-draft-resume__count");
  if (!bar || !sheet || !count) {
    return;
  }
  const ctx: Bar = { root: root, bar: bar, sheet: sheet, count: count };
  // 띠가 처음부터 보이므로 목록이 오기 전에 눌러도 열리게 여기서 한 번만 붙인다.
  ctx.bar.addEventListener("click", function () {
    const open = ctx.sheet.hidden;
    ctx.sheet.hidden = !open;
    ctx.bar.setAttribute("aria-expanded", open ? "true" : "false");
  });
  fetch(LIST_URL, { credentials: "same-origin" })
    .then(function (res) {
      if (!res.ok) {
        return null;
      }
      return res.json();
    })
    .then(function (body: { success?: boolean; data?: { drafts?: Draft[] } } | null) {
      if (!body || body.success !== true || !body.data) {
        return;
      }
      const drafts = body.data.drafts;
      render(ctx, Array.isArray(drafts) ? drafts : []);
    })
    .catch(function () {
      /* 초안 줄이 없다고 첫 화면이 망가지면 안 된다 — 조용히 접는다. */
    });
}

export function startDraftResume(): void {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init); // perf-ok: DOMContentLoaded 는 문서마다 한 번만 울린다
  } else {
    init();
  }
  document.addEventListener("foms:main-content-swapped", init); // perf-ok: 바깥 틀이 문서마다 한 번만 싣는다
  document.addEventListener("foms:erp-shell-fragment-swapped", init); // perf-ok: 바깥 틀이 문서마다 한 번만 싣는다
}
