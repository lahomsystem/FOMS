/** 제품 칸과 규격 칸을 그린다. */
import { coerceAmount, defaultConsult, escapeHtml, formatWon, itemJasuDisplay } from './amounts';
import type { Fields, Item } from './model';
import { itemsList } from './order-values';
import { state } from './state';

/** 제품을 고르는 단추 줄. */
function renderItemChips(): string {
  const list = itemsList();
  let chips = list
    .map(function (item, idx) {
      const name = (item && (item.product_name || item.name)) || "제품 " + (idx + 1);
      const active = idx === state.activeItem ? " is-active" : "";
      return (
        '<button type="button" class="foms-tmf__chip' +
        active +
        '" data-tmf-item="' +
        idx +
        '">' +
        (idx + 1) +
        ". " +
        escapeHtml(name) +
        "</button>"
      );
    })
    .join("");
  chips +=
    '<button type="button" class="foms-tmf__chip foms-tmf__chip--add" data-tmf-add-item>' +
    '<i class="fas fa-plus" aria-hidden="true"></i> 항목 추가</button>';
  return '<div class="foms-tmf__chips" role="group" aria-label="제품 항목 선택">' + chips + "</div>";
}

/** 규격 한 줄에서 가로 · 깊이 · 높이 가운데 하나를 글자로 꺼낸다. 예전 주문은 짧은 이름(w · d · h)으로 적혀 있다. */
export function specDim(row: Fields | null | undefined, primary: string, legacy: string): string {
  if (!row || typeof row !== "object") return "";
  let v = row[primary];
  if (v == null) v = row[legacy];
  return v == null ? "" : String(v);
}

function renderSpecRow(itemIdx: number, rowIdx: number, row: Fields | null, rowCount: number): string {
  const w = escapeHtml(specDim(row, "spec_width", "w"));
  const d = escapeHtml(specDim(row, "spec_depth", "d"));
  const h = escapeHtml(specDim(row, "spec_height", "h"));
  const rowLabelBar =
    '<div class="foms-tmf__spec-rowhead">' +
    '<span class="foms-tmf__spec-rowlabel">규격 ' +
    (rowIdx + 1) +
    "</span>" +
    (rowCount > 1
      ? '<button type="button" class="foms-tmf__spec-del" data-tmf-del-spec-row="' +
        rowIdx +
        '" aria-label="규격 행 삭제"><i class="fas fa-minus" aria-hidden="true"></i></button>'
      : "") +
    "</div>";
  function box(dim: string, label: string, value: string): string {
    return (
      '<div class="foms-tmf__numfield">' +
      '<label class="foms-tmf__numlabel">' +
      label +
      "</label>" +
      '<div class="foms-tmf__numwrap">' +
      '<input class="foms-tmf__num" type="text" inputmode="numeric" autocomplete="off" ' +
      'data-tmf-spec="' +
      dim +
      '" data-item-index="' +
      itemIdx +
      '" data-row-index="' +
      rowIdx +
      '" value="' +
      value +
      '" aria-label="' +
      label +
      '">' +
      '<span class="foms-tmf__unit">mm</span>' +
      "</div>" +
      "</div>"
    );
  }
  return (
    '<div class="foms-tmf__spec-row">' +
    rowLabelBar +
    '<div class="foms-tmf__numgrid">' +
    box("width", "W (가로·총폭)", w) +
    box("depth", "D (깊이)", d) +
    box("height", "H (높이)", h) +
    "</div>" +
    "</div>"
  );
}

export function renderItemSpec(): string {
  const list = itemsList();
  const item = list[state.activeItem];
  if (!item) return "";
  const rows: (Fields | null)[] = Array.isArray(item.spec_rows) && item.spec_rows.length ? item.spec_rows : [{}];
  const rowsHtml = rows
    .map(function (row, rIdx) {
      return renderSpecRow(state.activeItem, rIdx, row, rows.length);
    })
    .join("");
  const addRow =
    '<button type="button" class="foms-tmf__spec-add" data-tmf-add-spec-row>' +
    '<i class="fas fa-plus" aria-hidden="true"></i> 복합 규격 행 추가</button>';
  const jasu = itemJasuDisplay(item);
  const jasuHtml =
    '<div class="foms-tmf__jasu"' +
    (jasu ? "" : " hidden") +
    '>자수 (W/300) <strong>' +
    escapeHtml(jasu) +
    "</strong></div>";
  return rowsHtml + addRow + jasuHtml;
}

function itemFieldRow(
  label: string,
  field: string,
  value: string,
  opts?: { full?: boolean; placeholder?: string; inputmode?: string },
): string {
  opts = opts || {};
  const full = opts.full ? " foms-tmf__ffield--full" : "";
  const ph = opts.placeholder ? ' placeholder="' + escapeHtml(opts.placeholder) + '"' : "";
  const mode = opts.inputmode ? ' inputmode="' + opts.inputmode + '"' : "";
  return (
    '<div class="foms-tmf__ffield' +
    full +
    '"><label class="foms-tmf__flabel">' +
    escapeHtml(label) +
    "</label>" +
    '<input class="foms-tmf__finput" type="text" autocomplete="off"' +
    mode +
    ' data-tmf-itemfield="' +
    field +
    '" value="' +
    escapeHtml(value) +
    '"' +
    ph +
    "></div>"
  );
}

function itemPriceRow(value: unknown): string {
  const amt = coerceAmount(value);
  return (
    '<div class="foms-tmf__ffield"><label class="foms-tmf__flabel">항목 금액 (원)</label>' +
    '<input class="foms-tmf__finput foms-tmf__finput--amount" type="text" inputmode="numeric" autocomplete="off" ' +
    'data-tmf-itemfield="price" value="' +
    escapeHtml(amt > 0 ? formatWon(amt) : "") +
    '" placeholder="0"></div>'
  );
}

/** 지금 고른 제품에 붙는 사진을 찍거나 고르는 단추. */
function renderItemUpload(): string {
  return (
    '<div class="foms-tmf__uploads foms-tmf__uploads--item">' +
    '<label class="foms-tmf__uploadbtn"><i class="fas fa-camera" aria-hidden="true"></i><span>항목 사진 촬영</span>' +
    '<input type="file" accept="image/*" capture="environment" data-tmf-upload="item" hidden></label>' +
    '<label class="foms-tmf__uploadbtn"><i class="fas fa-images" aria-hidden="true"></i><span>항목 사진 선택</span>' +
    '<input type="file" accept="image/*,video/*" multiple data-foms-no-capture data-tmf-upload="item" hidden></label>' +
    "</div>"
  );
}

/** 몇 번째 제품인지와 지우기 단추. 하나뿐이면 지울 수 없다. */
function renderItemHead(count: number): string {
  return (
    '<div class="foms-tmf__item-head">' +
    '<span class="foms-tmf__item-headlabel">항목 ' +
    (state.activeItem + 1) +
    " / " +
    count +
    "</span>" +
    (count > 1
      ? '<button type="button" class="foms-tmf__item-del" data-tmf-del-item="' +
        state.activeItem +
        '"><i class="fas fa-trash" aria-hidden="true"></i> 이 항목 삭제</button>'
      : "") +
    "</div>"
  );
}

function renderItemName(item: Item): string {
  return (
    '<div class="foms-tmf__ffield foms-tmf__ffield--full">' +
    '<label class="foms-tmf__flabel">제품명</label>' +
    '<input class="foms-tmf__finput" type="text" autocomplete="off" data-tmf-field="product_name" value="' +
    escapeHtml((item && item.product_name) || "") +
    '" placeholder="예: 붙박이장 W2400"></div>'
  );
}

/** 규격 아래에 놓이는 색상 · 옵션 · 금액 · 날짜와 추가 입력. */
function renderItemDetails(item: Item): string {
  return (
    '<div class="foms-tmf__formgrid">' +
    itemFieldRow("색상", "color", defaultConsult(item.color), { placeholder: "상담" }) +
    itemFieldRow("옵션", "option_detail", defaultConsult(item.option_detail), { placeholder: "상담" }) +
    itemFieldRow("손잡이", "handle", defaultConsult(item.handle), { placeholder: "상담" }) +
    itemFieldRow("내부", "internal", defaultConsult(item.internal), { placeholder: "상담" }) +
    itemFieldRow("기타 / 설치위치", "misc", defaultConsult(item.misc), { full: true, placeholder: "상담" }) +
    itemPriceRow(item.price) +
    itemFieldRow("항목 실측일", "measurement_date", String(item.measurement_date || ""), {
      placeholder: "예: 2026-07-11",
    }) +
    itemFieldRow("항목 시공일", "construction_date", String(item.construction_date || ""), {
      placeholder: "예: 2026-07-24",
    }) +
    "</div>" +
    '<div class="foms-tmf__ffield foms-tmf__ffield--full"><label class="foms-tmf__flabel">추가 입력</label>' +
    '<textarea class="foms-tmf__textarea" rows="2" data-tmf-itemfield="extra_input" placeholder="현장 특이·주의사항">' +
    escapeHtml(String(item.extra_input || "")) +
    "</textarea></div>"
  );
}

export function renderItemBody(): string {
  const list = itemsList();
  if (!list.length) {
    return (
      renderItemChips() +
      '<div class="foms-tmf__empty-note">제품 항목이 없습니다. [+ 항목 추가]로 항목을 추가하세요.</div>'
    );
  }
  // activeItem 은 제품을 더하고 지울 때마다 목록 안으로 맞춰진다.
  const item = list[state.activeItem] as Item;
  return (
    renderItemChips() +
    renderItemHead(list.length) +
    renderItemName(item) +
    '<div class="foms-tmf__spec" data-tmf-spec-panel>' +
    renderItemSpec() +
    "</div>" +
    renderItemDetails(item) +
    renderItemUpload()
  );
}

export function renderItemsCard(): string {
  return (
    '<section class="foms-tmf__section">' +
    '<h5 class="foms-tmf__title">실측 기록 · 제품 항목 ' +
    itemsList().length +
    "</h5>" +
    '<div data-tmf-item-body>' +
    renderItemBody() +
    "</div></section>"
  );
}
