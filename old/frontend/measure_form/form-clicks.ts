/** 양식 안의 단추를 누르면 할 일. 제품과 규격 줄, 사진, 변환 글, 보내기, 저장이 부딪혔을 때의 띠. */
import { listen } from '../shell/listen';
import { requestPush, requestAlimtalk } from './send';
import { copyConversionText, refreshConversionText } from './conversion-text';
import { load } from './load';
import { writeSpecText } from './item-edits';
import type { Fields } from './model';
import { itemsList } from './order-values';
import { openPhoto } from './photos';
import { hasUnsavedConflict, refreshBaseline, saveNow, scheduleAutosave } from './save';
import { requestShare } from './share-link';
import { formEl, isOpen, setStatus, state } from './state';
import { refreshItemBody, refreshSpecPanel, updateDerivedAmounts } from './tabs';

const numberOf = (button: Element, name: string, missing: string): number =>
  parseInt(button.getAttribute(name) || missing, 10);

// 새 제품의 빈칸은 저장할 때와 같이 '상담'으로 채워 둔다.
function addItem(): void {
  if (!Array.isArray(state.structured.items)) state.structured.items = [];
  state.structured.items.push({
    product_name: "",
    spec_rows: [{}],
    color: "상담",
    option_detail: "상담",
    handle: "상담",
    internal: "상담",
    misc: "상담",
  });
  state.activeItem = state.structured.items.length - 1;
  refreshItemBody();
  scheduleAutosave();
}

function deleteItem(button: Element): void {
  const list = itemsList();
  if (list.length <= 1) {
    setStatus("최소 1개 항목이 필요합니다.", "error");
    return;
  }
  const index = numberOf(button, "data-tmf-del-item", "-1");
  if (!(index >= 0 && index < list.length)) return;
  list.splice(index, 1);
  if (state.activeItem >= list.length) state.activeItem = list.length - 1;
  refreshItemBody();
  updateDerivedAmounts();
  scheduleAutosave();
}

function addSpecRow(): void {
  const item = itemsList()[state.activeItem];
  if (!item) return;
  if (Array.isArray(item.spec_rows)) item.spec_rows.push({});
  else item.spec_rows = [{}];
  refreshSpecPanel();
  scheduleAutosave();
}

function deleteSpecRow(button: Element): void {
  const item = itemsList()[state.activeItem];
  if (!item || !Array.isArray(item.spec_rows)) return;
  const rows: Fields[] = item.spec_rows;
  const index = numberOf(button, "data-tmf-del-spec-row", "-1");
  if (!(index >= 0 && index < rows.length)) return;
  rows.splice(index, 1);
  if (!rows.length) rows.push({});
  writeSpecText(item, rows);
  refreshSpecPanel();
  scheduleAutosave();
}

function openItem(button: Element): void {
  const index = numberOf(button, "data-tmf-item", "0");
  if (index === state.activeItem) return;
  state.activeItem = index;
  refreshItemBody();
}

function makeText(): void {
  refreshConversionText();
  setStatus("변환 텍스트 생성됨", "saved");
}

// 서버의 최신 번호로 맞춘 뒤 내가 적은 것을 다시 보낸다. 그사이 또 바뀌면 띠가 다시 뜬다.
async function saveMine(): Promise<void> {
  const orderId = state.orderId;
  await refreshBaseline(orderId, true, true);
  if (!isOpen(orderId)) return;
  const banner = formEl()?.querySelector<HTMLElement>("[data-tmf-banner]");
  if (banner) banner.hidden = true;
  state.conflict = false;
  void saveNow({ explicit: true });
}

function loadLatest(): void {
  if (hasUnsavedConflict() && !window.confirm("최신 내용을 불러오면 입력한 내용이 사라집니다. 불러올까요?")) return;
  void load(state.orderId, state.ctx);
}

// 위에서부터 처음 맞는 하나만 한다.
const BUTTONS: readonly [selector: string, run: (button: Element) => void][] = [
  ["[data-tmf-add-item]", addItem],
  ["[data-tmf-del-item]", deleteItem],
  ["[data-tmf-add-spec-row]", addSpecRow],
  ["[data-tmf-del-spec-row]", deleteSpecRow],
  ["[data-tmf-item]", openItem],
  ["[data-tmf-photo]", (button) => { openPhoto(numberOf(button, "data-tmf-photo", "0")); }],
  ["[data-tmf-gen-text]", makeText],
  ["[data-tmf-copy-text]", copyConversionText],
  ["[data-tmf-push-measurement]", () => { requestPush("measurement"); }],
  ["[data-tmf-push-drawing]", () => { requestPush("drawing"); }],
  ["[data-tmf-alimtalk-send]", requestAlimtalk],
  ["[data-tmf-share-open]", requestShare],
  ["[data-tmf-overwrite]", () => { void saveMine(); }],
  ["[data-tmf-refresh]", loadLatest],
];

function onClick(ev: MouseEvent): void {
  const target = ev.target;
  if (!state || !(target instanceof Element) || !target.closest("[data-foms-tmf]")) return;
  for (const [selector, run] of BUTTONS) {
    const button = target.closest(selector);
    if (!button) continue;
    ev.preventDefault();
    run(button);
    return;
  }
}

/** 양식 안의 단추를 듣는다. */
export function startClicks(leaving: AbortSignal): void {
  listen(leaving, document, "click", onClick);
}
