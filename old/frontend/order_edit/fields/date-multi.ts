/** 날짜를 여러 날 고르는 칸. */
import { offer } from '../../shell/hub';
import { DAY, type DateInput, type Picker, focusDay, mountView } from './date-multi-view';

type DayCell = HTMLElement & { dateObj?: Date };
type Hook = (dates: Date[], text: string, picker: Picker) => void;

interface PickerOptions {
  [name: string]: unknown;
  onReady?: Hook | Hook[];
  onOpen?: Hook | Hook[];
  onClose?: Hook | Hook[];
  onChange?: Hook | Hook[];
}

type CalendarPage = Window & {
  ErpDateMulti?: unknown;
  flatpickr?: (input: DateInput, options: PickerOptions) => Picker;
  fomsUiZoom?: () => number;
};

const GAP = 12;

/** 모바일 폼 칸인가. 항목 줄은 문서에 붙기 전에 달력을 붙이므로(erpNewItemRow) 그때는 문서에 모바일 폼이 있는지로 본다.
 *  erpNewItemRow 가 모바일 칸 모양을 고를 때 쓰는 erpIsMobileFormContext 와 같은 판정이다. */
function isPhoneForm(input: DateInput): boolean {
  if (input.isConnected) return !!input.closest('.erp-order-mobile-form');
  return !!document.querySelector('.erp-order-mobile-form');
}

function hookList(first: Hook | Hook[] | undefined, second: Hook | Hook[] | undefined): Hook[] {
  return ([] as Hook[]).concat(first || [], second || []);
}

function noPosition(): void {
  // 폰 달력 자리는 CSS(.erp-fp-sheet — 화면 아래)가 정한다. flatpickr 가 칸 옆 좌표를 넣지 않게 비워 둔다.
}

/** 달력 아래 줄: [확인](PC · 폰), 폰은 왼쪽에 [지우기]도. 여러 날짜 달력은 날짜를 눌러도 저절로 닫히지 않는다. */
function addBar(fp: Picker, phone: boolean): void {
  const cal = fp.calendarContainer;
  if (!cal || cal.querySelector('.erp-fp-done-bar')) return;
  const bar = document.createElement('div');
  bar.className = 'erp-fp-done-bar';
  if (phone) {
    const clearBtn = document.createElement('button');
    clearBtn.type = 'button';
    clearBtn.className = 'erp-fp-clear-btn';
    clearBtn.textContent = '지우기';
    // 보던 달은 그대로 두고(toInitial=false) 고른 날짜만 비운다. change 이벤트가 나가 저절로 저장이 잡는다.
    clearBtn.addEventListener('click', function () { fp.clear(true, false); });
    bar.appendChild(clearBtn);
  }
  const doneBtn = document.createElement('button');
  doneBtn.type = 'button';
  doneBtn.className = 'erp-fp-done-btn';
  doneBtn.innerHTML = '<i class="fas fa-check"></i> 확인';
  doneBtn.addEventListener('click', function () { fp.close(); });
  bar.appendChild(doneBtn);
  cal.appendChild(bar);
}

/** 자판으로 날짜를 고르면 flatpickr 가 날짜 칸을 새로 그려 포커스가 사라지고, 다음 화살표 · Escape 가 안 먹는다.
 *  자판으로 움직일 때만 방금 고른 날짜 칸에 포커스를 되돌린다(손가락으로 누를 때는 포커스 표시를 만들지 않는다). */
function keepKeyboardFocus(fp: Picker): void {
  const cal = fp.calendarContainer;
  if (!fp._erpByKeyboard || !fp.isOpen || cal.contains(document.activeElement)) return;
  const picked = fp.latestSelectedDateObj && fp.latestSelectedDateObj.getTime();
  const days = cal.querySelectorAll<DayCell>(DAY);
  for (let i = 0; i < days.length; i += 1) {
    // i 는 늘 칸 수 안이다.
    if (days[i]!.dateObj && days[i]!.dateObj!.getTime() === picked) {
      days[i]!.focus();
      return;
    }
  }
  focusDay(fp);
}

/** 폰: 달력이 올라오면 그 칸이 판에 가리지 않게 칸을 판 위로 올린다(고르는 동안 칸 글이 바로 바뀌는 게 보이게).
 *  안쪽이 따로 스크롤되는 곳(태블릿 옆 시트 · 분할 칸)도 있어 scrollIntoView 에 맡기고, 판 높이만큼을 칸의
 *  scroll-margin-bottom(CSS --erp-fp-sheet-h)으로 준다. 판이 화면을 거의 덮으면(가로 폰) 올릴 자리가 없어 그대로 둔다. */
function keepViewAboveSheet(fp: Picker): void {
  const view = fp.input && fp.input._erpDateView;
  if (!view || !fp.isOpen) return;
  // 판은 올라오는 중(transform)이라 top 을 바로 읽으면 아래로 치우친다. 화면 아래에 붙으니 높이로 자리를 센다.
  const sheetH = fp.calendarContainer.getBoundingClientRect().height;
  const sheetTop = window.innerHeight - sheetH;
  const rect = view.getBoundingClientRect();
  if (rect.bottom + GAP <= sheetTop || sheetTop - GAP < rect.height) return;
  // rect 는 화면 크기 배율(html zoom)이 붙은 값, CSS 값은 배율 전 값.
  const page = window as CalendarPage;
  const zoom = typeof page.fomsUiZoom === 'function' ? Number(page.fomsUiZoom()) || 1 : 1;
  view.style.setProperty('--erp-fp-sheet-h', Math.ceil(sheetH / zoom) + 'px');
  view.scrollIntoView({ block: 'nearest' });
}

function onSheetOpen(_dates: Date[], _str: string, fp: Picker): void {
  const input = fp.input;
  // 이 함수는 보기 칸을 붙인 폰 달력에만 건다.
  input._erpDateView!.setAttribute('aria-expanded', 'true');
  // 바로 고치는 저장은 칸이 포커스를 받을 때 '바꾸기 전 값'을 적는다(칸 focus · #erp-items focusin).
  // 폰의 입력 칸은 숨어 포커스를 못 받으므로 달력이 열리는 때를 같은 신호로 알린다(포커스는 옮기지 않아 자판이 안 뜬다).
  input.dispatchEvent(new FocusEvent('focus'));
  input.dispatchEvent(new FocusEvent('focusin', { bubbles: true }));
  keepViewAboveSheet(fp);
}

function onSheetClose(_dates: Date[], _str: string, fp: Picker): void {
  const view = fp.input._erpDateView!;
  view.setAttribute('aria-expanded', 'false');
  // [확인] · Escape 로 닫으면 포커스를 보기 칸으로 돌린다. 다른 칸을 눌러 닫힌 때는 그 칸에 둔다.
  const active = document.activeElement;
  if (!active || active === document.body || active === view || fp.calendarContainer.contains(active)) {
    view.focus({ preventScroll: true });
  }
}

/** 폰에서 달력 판을 화면 아래에 띄우는 모양과 동작. */
function dressSheet(fp: Picker): void {
  fp.calendarContainer.classList.add('erp-fp-sheet');
  fp.calendarContainer.addEventListener('keydown', function () { fp._erpByKeyboard = true; }, true);
  fp.calendarContainer.addEventListener('pointerdown', function () { fp._erpByKeyboard = false; }, true);
  // 해 칸은 숫자 입력이라 누르면 자판이 뜬다. 폰은 읽기만 한다(해는 앞뒤 달 단추로 넘어간다).
  if (fp.currentYearElement) fp.currentYearElement.readOnly = true;
}

function baseOptions(ex: PickerOptions, phone: boolean): PickerOptions {
  return Object.assign({}, ex, {
    mode: 'multiple',
    dateFormat: 'Y-m-d',
    locale: 'ko',
    // 손으로 치기는 PC 만. 폰은 입력 칸을 숨기고 보기 칸을 눌러 달력만 연다(자판이 안 올라온다).
    allowInput: !phone,
    onReady: hookList(function (_d, _s, fp) {
      addBar(fp, phone);
      if (!phone) return;
      dressSheet(fp);
    }, ex.onReady)
  });
}

function addPhoneOptions(opts: PickerOptions, ex: PickerOptions, view: HTMLElement): void {
  opts.position = noPosition;
  // 보기 칸을 눌러도 '달력 밖을 눌렀다'로 닫지 않는다(인스턴스마다 새 배열이다. flatpickr 기본 배열은 모두가 같이 쓴다).
  opts.ignoredFocusElements = [view];
  opts.onOpen = hookList(ex.onOpen, onSheetOpen);
  opts.onClose = hookList(ex.onClose, onSheetClose);
  // 날짜를 더하면 칸이 줄바꿈으로 길어진다. 그때도 칸 아래 끝이 판에 안 덮이게 한다.
  opts.onChange = hookList(ex.onChange, function (_d, _s, fp) {
    keepKeyboardFocus(fp);
    keepViewAboveSheet(fp);
  });
}

/**
 * 여러 날짜 달력을 칸에 붙인다. 이미 붙어 있거나 flatpickr 가 없으면 아무것도 안 한다.
 *
 * @param input 달력을 붙일 입력 칸(저장 값이 들어 있는 칸).
 * @param extra 더할 flatpickr 옵션(onReady · onOpen 같은 훅은 이 파일 훅과 함께 부른다).
 */
function attach(input: DateInput | null | undefined, extra?: PickerOptions): Picker | undefined {
  const page = window as CalendarPage;
  if (!input || typeof page.flatpickr !== 'function') return undefined;
  if (input._flatpickr) return input._flatpickr;
  const ex = extra || {};
  const phone = isPhoneForm(input);
  const opts = baseOptions(ex, phone);
  if (phone) addPhoneOptions(opts, ex, mountView(input));
  return page.flatpickr(input, opts);
}

export function startDateMulti(): void {
  if ((window as CalendarPage).ErpDateMulti) return;

  offer('ErpDateMulti', { attach: attach }, { forOldScripts: true });
}
