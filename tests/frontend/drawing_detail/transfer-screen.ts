/** 전달 창 · '공장 진행' 칸 · 휴대폰 단추를 옛 스크립트와 새 엔트리로 눌러 보는 도구. 보낸 요청과 남은 화면을 차례대로 적는다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { json } from '../support/server';
import { bundleText, choose, Screen } from './card-screen';
import { calm, hung, runOldFile, same, type Side } from './document';

/** 옛 파일 이름 → 새 엔트리. 앞의 셋은 `drawing_base` 가 이미 내놓은 것이라, 새것끼리 맞물리는지도 함께 본다. */
const MAINS: Record<string, () => Promise<unknown>> = {
  'drawing/drawing-fix-send': () => import('../../../frontend/drawing_base/fix/send-main'),
  'drawing/pen-final-ask': () => import('../../../frontend/drawing_base/fix/pen-final-main'),
  'drawing/transfer-compare': () => import('../../../frontend/drawing_base/compare/main'),
  'drawing/sheet-factory': () => import('../../../frontend/drawing_base/fix/sheet-factory-main'),
  'drawing/workbench-transfer-fix': () => import('../../../frontend/drawing_detail/cards/transfer-fix-main'),
  'drawing/drawing-item-link': () => import('../../../frontend/drawing_detail/cards/item-link-main'),
  'drawing/workbench-drawing-fix': () => import('../../../frontend/drawing_detail/cards/fix-main'),
  'drawing/workbench-factory-request': () => import('../../../frontend/drawing_detail/cards/factory-request-main'),
  'drawing/workbench-remake': () => import('../../../frontend/drawing_detail/cards/remake-main'),
  'drawing/workbench-sheet-factory': () => import('../../../frontend/drawing_detail/cards/sheet-factory-main'),
  'foms/drawing-handoff': () => import('../../../frontend/drawing_detail/cards/handoff-main'),
  'foms/drawing-cancel-warn-mobile': () => import('../../../frontend/drawing_detail/cards/cancel-warn-mobile-main'),
};

/** 옛 화면도 새 엔트리를 그대로 부르는 것. */
const SHARED = new Set(['drawing/transfer-compare', 'drawing/workbench-transfer-fix', 'drawing/drawing-item-link']);

const NAMES = [
  'FomsFixSend', 'FomsPenFinal', 'FomsTransferCompare', 'FomsItemLink', 'FomsWorkbenchFix', '__FOMS_DFX_WB_BOUND', '__DW_DRAWING_FIX_BOUND', '__FOMS_DRAWING_HANDOFF_BOUND',
  '__FOMS_DW_CANCEL_WARN_BOUND', 'fomsShowToast', 'fomsUrgentCall', 'GlobalImageViewer', 'bootstrap', 'scrolled',
  'FomsSheetFactory', 'FomsFactoryRequest', '__DW_FACTORY_REQUEST_BOUND', '__DW_REMAKE_BOUND', '__DW_SHEET_FACTORY_BOUND',
];

export class CardScreen extends Screen {
  /** 화면에 뜬 안내 글. */
  readonly toasts: string[] = [];

  constructor(side: Side) {
    super(side);
    hung.fomsShowToast = (...said: string[]) => this.say('알린다', said);
    window.alert = (text: string) => this.say('경고 창', [text]);
    vi.spyOn(window.location, 'href', 'set').mockImplementation((url) => { this.log.push(['옮긴다', url]); });
    vi.spyOn(window.location, 'assign').mockImplementation((url) => { this.log.push(['옮긴다', url]); });
    vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => `blob:${(file as File).name}`);
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { this.log.push(['그림을 놓아준다', url]); });
  }

  private say(how: string, said: string[]): void {
    const [text = '', ...rest] = said;
    const shown = this.side === '옛' ? bundleText(String(text)) : text;
    this.toasts.push(shown);
    this.log.push([how, shown, ...rest]);
  }

  override async load(side: Side, name: string): Promise<void> {
    vi.resetModules();
    if (side === '옛' && !SHARED.has(name)) runOldFile(name);
    else await MAINS[name]?.();
  }

  override look(name: string): void {
    if (this.side === '옛') {
      document.querySelectorAll('[role="alert"], [data-rmk-msg]').forEach((line) => {
        if (line.textContent?.includes('[object Object]')) line.textContent = bundleText(line.textContent);
      });
    }
    super.look(name);
    this.log.push(['꺼진 칸', ...Array.from(document.querySelectorAll<HTMLInputElement>('input:checked, button:disabled'), (each) => each.value || each.textContent)]);
  }

  /** 시계를 돌리고, 그사이 온 답까지 화면에 앉기를 기다린다. */
  async later(ms: number): Promise<void> {
    await calm();
    this.wait(ms);
    await calm();
    this.look(`${ms}ms 뒤`);
  }

  /** 누르기 말고 다른 일을 일으킨다. */
  async fire(selector: string, type: string): Promise<void> {
    need(document, selector).dispatchEvent(new Event(type, { bubbles: true }));
    await calm();
    this.look(`${selector} ${type}`);
  }
}

export async function sameCards<T>(scene: (screen: CardScreen) => Promise<T>): Promise<T> {
  const { read } = await same(NAMES, async (side) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const screen = new CardScreen(side);
    const read = await scene(screen);
    screen.look('끝');
    return { log: screen.log, read };
  });
  return read;
}

/** 새 상세 템플릿 폴더로 옮긴 템플릿 이름. 나머지는 옛 폴더에서 읽는다. */
const MOVED = new Set(['sheet_factory_macros', 'workbench_as_card', 'workbench_confirm_result', 'workbench_final_pen',
  'workbench_fix_progress', 'workbench_fix_requests', 'workbench_mobile_handoff', 'workbench_remake_card']);
const PHONE_PIECE = /\{%-?\s*include\s+'(drawing_detail\/workbench_mobile_(?:head|sheet|thread|action_bar|cancel_warn)\.html)'\s*%\}/g;

/** 템플릿 글. 휴대폰 화면은 나눠 담은 조각을 끼운 자리에 채워 한 글로 읽는다. */
function templateText(template: string): string {
  if (!MOVED.has(template)) return readFileSync(`templates/drawing/partials/${template}.html`, 'utf8');
  return readFileSync(`templates/drawing_detail/${template}.html`, 'utf8')
    .replace(PHONE_PIECE, (_whole, path: string) => readFileSync(`templates/${path}`, 'utf8').replace(/\r?\n$/, '')); // Jinja 처럼 끝 줄바꿈 하나를 뺀다.
}

/** 비교 칸의 자리는 따로 둔 조각에 있다. */
export const withCompare = (source: string): string => source.replace(/\{%-?\s*include 'drawing_base\/transfer_compare\.html'\s*-?%\}/, '<div data-dc-root hidden></div>');

/** 템플릿에서 두 글 사이를 떼어 Jinja 태그와 인라인 스크립트를 걷어 낸다. */
export function piece(template: string, from: string, to: string): HTMLElement {
  const source = templateText(template).replace(/\r\n/g, '\n');
  const start = source.indexOf(from);
  const end = source.indexOf(to, start);
  if (start < 0 || end < 0) throw new Error(`${template} 에 ${from} … ${to} 가 없습니다.`);
  const holder = document.createElement('div');
  holder.innerHTML = plainHtml(withCompare(source.slice(start, end))).replace(/<(script|link)[^>]*>(<\/script>)?/g, '').replace(/ on\w+="[^"]*"/g, '');
  return holder;
}

interface Config {
  order_id?: number;
  drawing_status?: string;
  drawing_files?: unknown[] | null;
}

export const THREE = [
  { key: 'k/d1.png', sheet_id: 's1', filename: '거실.png' },
  { key: 'k/d2.png', sheet_id: 's2', filename: '안방.png' },
  { key: 'k/d3.pdf', filename: '주방.pdf' },
];

/** 생산 · 시공 단계의 전달 창. 전달 대기 시트는 s2 · s9 이고 지금 도면은 `THREE` 다. */
export function transferModal(config: Config = {}): string {
  const holder = piece('workbench_detail_body', '<div class="modal fade" id="dwTransferModal"', '<div class="modal fade" id="dwRevisionModal"');
  const repeat = (selector: string, count: number, fill: (made: HTMLElement, index: number) => void): void => {
    const first = need(holder, selector);
    for (let index = 0; index < count; index += 1) {
      const made = first.cloneNode(true) as HTMLElement;
      fill(made, index);
      first.before(made);
    }
    first.remove();
  };
  repeat('#dw-transfer-pending-cards > div', 2, (made, index) => {
    const box = need<HTMLInputElement>(made, '.dw-pending-checkbox');
    box.setAttribute('value', ['s2', 's9'][index] ?? '');
    box.removeAttribute('checked');
    const card = need(made, '.dw-pending-card');
    card.dataset.sheetId = box.getAttribute('value') ?? '';
    card.dataset.key = `p/${card.dataset.sheetId}.png`;
    need(made, 'img').setAttribute('alt', `시트 ${card.dataset.sheetId}`);
  });
  holder.querySelectorAll('option').forEach((option) => option.removeAttribute('selected'));
  need(holder, 'option[value="APPEND"]').setAttribute('selected', '');
  need(holder, '#dw-transfer-preview').innerHTML = '<button type="button" data-file-index="1"><i id="drop-file"></i></button>';
  return configText({ order_id: 77, drawing_status: 'CONFIRMED', drawing_files: THREE, ...config }) + holder.innerHTML;
}

export function configText(config: Config | null): string {
  return `<script type="application/json" id="erp-drawing-workbench-config">${JSON.stringify(config)}</script>`;
}

export function setMode(value: string): void {
  need<HTMLSelectElement>(document, '#dw-transfer-mode').value = value;
}

export function tick(selector: string, isOn = true): void {
  need<HTMLInputElement>(document, selector).checked = isOn;
}

export async function upload(screen: CardScreen, ...files: File[]): Promise<void> {
  choose('#dw-transfer-files', files);
  await screen.fire('#dw-transfer-files', 'change');
}

/** 미리 보기의 답. */
export const planned = (plan: object | null) => json({ success: true, data: { plan } });

/** 지금 보이는 줄에서 고를 수 있는 도면. 고른 것에는 *, 꺼진 것에는 (꺼짐)을 붙인다. */
export function placeWords(): string[] {
  return Array.from(document.querySelectorAll<HTMLButtonElement>('.dc-old'), (button) => {
    const label = Array.from(button.childNodes).filter(({ nodeType }) => nodeType === 3).map(({ textContent }) => (textContent ?? '').trim()).join('');
    return `${label}${button.classList.contains('on') ? '*' : ''}${button.disabled ? '(꺼짐)' : ''}`;
  });
}

/** `row` 번째 도면의 자리를 고른다. `to` 는 지금 도면의 key 나 `NEW` 다. */
export async function placeRow(screen: CardScreen, row: number, to: string): Promise<void> {
  if (document.querySelector('.dc-list')) await screen.press(`.dc-list > button:nth-child(${row})`);
  await screen.press(`[data-dc="to"][data-value="${to}"]`);
}

export function sheetBox(sheetId: string): string {
  return `.dw-pending-checkbox[value="${sheetId}"]`;
}
