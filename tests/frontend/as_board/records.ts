/** 시험에 쓰는 AS 기록 조각과, 사진을 다루는 공용 스크립트의 흉내. */

type Note = (what: string, detail?: unknown) => void;

export const html = (text: string, status = 200) => () => new Response(text, { status, headers: { 'Content-Type': 'text/html' } });
export const submit = (): Event => new Event('submit', { bubbles: true, cancelable: true });

const BUTTONS = '<button type="button" class="as-tl-item__attach"></button><button type="button" class="as-tl-item__edit"></button>'
  + '<button type="button" class="as-tl-item__delete"></button>';

/** 기록 한 줄. */
export function entry(id: string, text = '문짝이 처졌음', more = ''): string {
  return `<div class="as-tl-item" data-log-id="${id}" data-log-type="memo"><div class="as-tl-item__meta"><span class="as-tl-chip as-tl-chip--memo">메모</span>
    ${BUTTONS}</div><div class="as-rchart-row__text"><div class="as-tl-item__body">${text}</div>${more}</div></div>`;
}

/** 표의 내용 칸. */
export function cell({ id = 7, anchor = '문짝이 처졌음', recent = '메모 전화함', count = 2 } = {}): string {
  return `<div class="as-tl-cell" data-order-id="${id}">${anchor && `<div class="as-tl-cell__anchor text-truncate">${anchor}</div>`}
    ${recent && `<div class="as-tl-cell__recent text-truncate">${recent}</div>`}<a href="#as-link">링크</a>${count
    ? `<button type="button" class="as-tl-cell__expand">타임라인 ${count}</button>` : '<button type="button" class="as-tl-cell__empty">기록 없음</button>'}</div>`;
}

const HEADER = `<span class="as-billing-state" data-billing-type="free">비용 무상</span><button type="button" class="as-billing-edit">판정 변경</button>
  <button type="button" class="btn as-sales-delivery-btn btn-outline-warning" data-sales-delivery-active="0">☐ 영업/전달</button>`;

/** 기록 창. */
export function timeline({ first = entry('A1'), stream = entry('L2', '전화함') + entry('L1', '자재 주문'), more = true } = {}): string {
  return `<div class="as-timeline" data-order-id="7"><div class="as-timeline__header">${HEADER}</div>${first && `<div class="as-timeline__anchor">${first}</div>`}
    <div class="as-timeline__presets"><button type="button" class="as-tl-preset" data-type="call" data-text="고객 부재중, 재연락 예정">부재중</button></div>
    <form class="as-timeline__quick-add" data-order-id="7"><select class="as-timeline__type"><option value="memo" selected>메모</option><option value="plan">방안</option>
    <option value="call">통화</option></select><textarea class="as-timeline__text"></textarea><button type="submit" class="as-timeline__submit">기록 추가</button></form>
    <div class="as-timeline__stream">${stream}</div>${more ? '<button type="button" class="as-timeline__more">이전 기록 더보기 (3)</button>' : ''}
    ${stream ? '' : '<div class="as-timeline__empty">기록 없음</div>'}</div>`;
}

/** 기록에 붙은 파일 하나. */
export function file(id: number, { image = true, drawing = false } = {}): string {
  return `<div class="as-rchart-file-wrap" draggable="true" data-attachment-id="${id}"><span class="as-attach-ord">${id}</span>
    <button type="button" class="as-rchart-file" data-file-url="/f/${id}" data-file-name="파일${id}" data-file-image="${image ? 1 : 0}"></button>
    ${drawing ? '<span class="foms-as-kind-tag foms-as-kind-tag--on-thumb">도면</span>' : ''}<button type="button"
    class="as-kind-flip${drawing ? ' as-kind-flip--on' : ''}" aria-pressed="${drawing}">도면</button>
    <button type="button" class="as-attach-nudge" data-dir="-1">▲</button><button type="button" class="as-attach-nudge" data-dir="1">▼</button></div>`;
}

export const files = (...all: string[]): string => `<div class="as-rchart-row__files">${all.join('')}</div>`;

const KINDS = `<div class="foms-as-kind"><button type="button" data-as-kind="" aria-pressed="true">사진</button><button type="button"
  data-as-kind="drawing" aria-pressed="false">도면</button></div>`;

/** 회차 차트. */
export function chart(rows = entry('L1'), { fault = false } = {}): string {
  return `<div class="as-rchart" data-order-id="7"><div class="as-rchart-head">${HEADER}<button type="button" class="as-fault-toggle" data-order-id="7"
    data-cycle-id="C2" data-fault-on="${fault ? 1 : 0}">시공 잘못</button></div>${rows}<form class="as-timeline__quick-add as-rchart-dock" data-order-id="7">
    <div class="as-rchart-seg"><button type="button" class="as-rchart-seg__btn" data-type="plan">방안</button><button type="button"
    class="as-rchart-seg__btn is-on" data-type="memo">메모</button></div><select class="as-timeline__type"><option value="plan">방안</option>
    <option value="memo" selected>메모</option></select><textarea class="as-timeline__text"></textarea><input type="file" class="as-rchart-dock__file" multiple hidden>
    ${KINDS}<div class="as-rchart-dock__preview as-attach-order" hidden></div><div class="as-rchart-dock__status" hidden></div>
    <button type="button" class="as-rchart-dock__pick">파일</button><button type="submit" class="as-timeline__submit">기록 추가</button>
    <button type="button" class="as-rchart-verdict-btn" data-verdict="resolved">완결</button><button type="button" class="as-rchart-verdict-btn"
    data-verdict="unresolved">미결 · 다음 회차</button></form></div>`;
}

export const picture = (name: string, type = 'image/png'): File => new File(['x'], name, { type, lastModified: 1 });

/** 요청에서 견줄 수 있는 값만 적는다. */
function plain(request: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(Object.entries(request).filter(([, value]) => typeof value !== 'function')
    .map(([name, value]) => [name, name === 'files' ? (value as File[]).map((one) => one.name) : value]));
}

/** 사진을 올리는 공용 스크립트. `failed` 는 실패한 장수다. */
export const uploads = (note: Note, failed = 0) => ({
  fomsUploadOrderAttachmentsBatch: async (request: Record<string, unknown> & { files: File[]; onUploadProgress?: (progress: object) => void }) => {
    note('올리기', plain(request));
    const total = request.files.length;
    request.onUploadProgress?.({ done: total / 2, total });
    note('올리는 중', document.querySelector('.as-rchart-dock__status')?.textContent);
    return { ok: total - failed, total };
  },
});

/** 올리기 전의 차례를 정하는 공용 스크립트. 담긴 파일 이름을 칸에 적는다. */
export const ordering = (note: Note) => ({
  fomsAsAttachmentOrder: {
    mount: (box: HTMLElement, options: object) => {
      note('차례 칸', [box.className, Object.keys(options)]);
      let kept: File[] = [];
      const set = (next: File[]): void => {
        kept = next;
        box.textContent = kept.map((one) => one.name).join(', ');
        box.hidden = !kept.length;
      };
      return { setFiles: set, addFiles: (more: File[]) => set([...kept, ...Array.from(more)]), getFiles: () => [...kept], clear: () => set([]) };
    },
  },
  fomsAsKindValue: (root: Element) => root.querySelector('[aria-pressed="true"][data-as-kind]')?.getAttribute('data-as-kind') ?? '',
});
