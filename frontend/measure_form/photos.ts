/** 사진을 보이고 올린다. */
import { ask } from '../shell/hub';
import { escapeHtml } from './amounts';
import type { Photo } from './model';
import { attachmentsUploadUrl, attachmentsUrl, formEl, isEditable, setStatus, state } from './state';

/** 서버가 주는 사진 한 장. */
interface PhotoFile extends Photo {
  url?: string | null;
  view_url?: string | null;
  small_url?: string | null;
  download_url?: string | null;
  filename?: string | null;
  key?: string | null;
  storage_key?: string | null;
}

interface BigViewer {
  open?: (files: object[], index: number) => void;
}

type Shrink = (file: File, options: { quality: number; pngToJpeg: boolean }) => Promise<File | null | undefined>;

/** 한 번에 고른 사진들을 어디에 올리는지. */
interface UploadPlan {
  orderId: string;
  category: string;
  itemIndex: number | null;
  /** 최종 도면이 있어도 올리겠다고 직원이 답했다. 남은 사진은 다시 묻지 않는다. */
  ackDrawingFinal: boolean;
}

type UploadAnswer = { success?: boolean; error?: unknown; message?: string } | null;

const VIDEO = /\.(mp4|webm|ogg|mov)$/i;

const isOpen = (orderId: string): boolean => !!state && state.orderId === orderId;

function photosHost(): HTMLElement | null {
  const form = formEl();
  return form ? form.querySelector<HTMLElement>("[data-tmf-photos]") : null;
}

// ── 사진 보이기 ───────────────────────────────────────────
function photoButton(att: PhotoFile, idx: number): string {
  const url = att.view_url || att.url || "";
  const name = att.filename || "사진";
  // 칸에는 작은 그림을 보이고, 눌러서 크게 볼 때(openPhoto) 원본을 연다.
  const inner = VIDEO.test(url) || VIDEO.test(name)
    ? '<span class="foms-tmf__photo-video"><i class="fas fa-play" aria-hidden="true"></i></span>'
    : '<img src="' + escapeHtml(att.small_url || url) + '" alt="' + escapeHtml(name) + '" loading="lazy">';
  return (
    '<button type="button" class="foms-tmf__photo" data-tmf-photo="' +
    idx +
    '" title="' +
    escapeHtml(name) +
    '">' +
    inner +
    "</button>"
  );
}

export function renderPhotos(): void {
  if (!photosHost()) return;
  const orderId = state.orderId;
  fetch(attachmentsUrl(orderId), { credentials: "same-origin" })
    .then(function (res) {
      return res.json();
    })
    .then(function (data: { success?: boolean; attachments?: unknown } | null) {
      const host = photosHost();
      if (!isOpen(orderId) || !host) return;
      const list: PhotoFile[] = data && data.success && Array.isArray(data.attachments) ? data.attachments : [];
      state.photos = list as Photo[];
      host.innerHTML = list.length
        ? list.map(photoButton).join("")
        : '<div class="foms-tmf__photo-empty">등록된 실측 사진이 없습니다.</div>';
    })
    .catch(function () {
      const host = photosHost();
      if (isOpen(orderId) && host) host.innerHTML = '<div class="foms-tmf__photo-empty">사진을 불러오지 못했습니다.</div>';
    });
}

function viewerFile(att: PhotoFile): object {
  return {
    url: att.view_url || att.url || "",
    view_url: att.view_url || att.url || "",
    download_url: att.download_url || "",
    filename: att.filename || "사진",
    key: att.key || att.storage_key || null,
  };
}

/** 사진을 크게 본다. 크게 보는 창이 화면에 없으면 새 탭에 연다. */
export function openPhoto(idx: number): void {
  const list = (state && Array.isArray(state.photos) ? state.photos : []) as PhotoFile[];
  if (!list.length) return;
  const viewer = ask<BigViewer>("GlobalImageViewer");
  if (viewer && typeof viewer.open === "function") {
    viewer.open(list.map(viewerFile), idx);
    return;
  }
  const one = list[idx];
  const url = one && (one.view_url || one.url);
  if (url) window.open(url, "_blank", "noopener");
}

// ── 사진 올리기 ───────────────────────────────────────────
/** 휴대폰 · 태블릿 사진은 커서 다른 화면처럼 줄여 올린다. 줄이지 못하면 원본을 올린다. */
async function shrinkOne(file: File, category: string): Promise<File> {
  const shrink = ask<Shrink>("compressImageFile");
  if (typeof shrink !== "function") return file;
  const isPhoto = ask<(category: string) => boolean>("fomsIsPhotoCategory");
  try {
    return (await shrink(file, { quality: 0.8, pngToJpeg: !!(isPhoto && isPhoto(category)) })) || file;
  } catch {
    return file;
  }
}

async function sendPhoto(plan: UploadPlan, file: File): Promise<UploadAnswer> {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("category", plan.category);
  if (plan.itemIndex != null) fd.append("item_index", String(plan.itemIndex));
  if (plan.ackDrawingFinal) fd.append("ack_drawing_final", "1");
  const res = await fetch(attachmentsUploadUrl(plan.orderId), { method: "POST", credentials: "same-origin", body: fd });
  return res.json();
}

/** 도면팀의 최종 도면이 이미 있으면 서버가 되묻는다. 직원에게 한 번 묻고, 올리겠다고 하면 같은 사진을 다시 보낸다. */
async function uploadOne(plan: UploadPlan, file: File): Promise<boolean> {
  const small = await shrinkOne(file, plan.category);
  let answer = await sendPhoto(plan, small);
  if (answer && answer.error === "DRAWING_FINAL_EXISTS" && !plan.ackDrawingFinal) {
    const askText = (answer.message || "도면팀 최종 도면이 이미 있습니다.") + " 그래도 올릴까요?";
    if (window.confirm(askText)) {
      plan.ackDrawingFinal = true;
      answer = await sendPhoto(plan, small);
    }
  }
  return !!(answer && answer.success);
}

/** 제품 사진은 지금 고른 제품에, 현장 사진은 직원이 고른 종류로 올린다. */
function uploadPlan(input: HTMLInputElement): UploadPlan {
  const form = formEl();
  const catEl = form ? form.querySelector<HTMLSelectElement>("[data-tmf-photo-cat]") : null;
  const ofItem = input.getAttribute("data-tmf-upload") === "item";
  return {
    orderId: state.orderId,
    category: (!ofItem && catEl && catEl.value) || "measurement",
    itemIndex: ofItem ? state.activeItem : null,
    ackDrawingFinal: false,
  };
}

function showUploadResult(total: number, failed: number): void {
  if (failed) setStatus("사진 " + (total - failed) + "/" + total + " 업로드 (실패 " + failed + ")", failed === total ? "error" : "saved");
  else setStatus("사진 " + total + "장 업로드 완료", "saved");
  renderPhotos();
}

/** 고른 사진을 한 장씩 차례로 올린다. 한 장이 실패해도 나머지는 계속 올린다. */
export async function uploadFiles(input: HTMLInputElement): Promise<void> {
  if (!state || !isEditable()) return;
  const files = Array.from((input && input.files) || []);
  if (!files.length) return;
  const plan = uploadPlan(input);
  const total = files.length;
  let failed = 0;
  setStatus("사진 업로드 중… (0/" + total + ")", "saving");
  for (const [i, file] of files.entries()) {
    try {
      if (!(await uploadOne(plan, file))) failed += 1;
      if (isOpen(plan.orderId)) setStatus("사진 업로드 중… (" + (i + 1) + "/" + total + ")", "saving");
    } catch {
      failed += 1;
    }
  }
  input.value = "";
  if (isOpen(plan.orderId)) showUploadResult(total, failed);
}
