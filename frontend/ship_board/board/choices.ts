/** 칸에 적을 때 골라 쓰는 값. 출고 설정에 적힌 것 뒤에 이 브라우저가 기억한 것을 붙인다. */
import type { SavedKind } from './saved-values';
import { savedValues } from './saved-values';

type Settings = Partial<Record<SavedKind, unknown>>;

interface SettingsReply {
  success?: boolean;
  settings?: Settings;
}

/** 처음 실린 묶음이 계속 일하므로(`main.ts`) 한 번 받은 설정은 화면을 옮겨 다녀도 남는다. 새로 받기 전이나 받지 못했을 때 쓴다. */
let settings: Settings = {};

/** 설정의 시공자는 이름과 색을 함께 적은 것일 수 있다. */
function textOf(kind: SavedKind, value: unknown): string {
  const { name, text } = (value ?? {}) as { name?: unknown; text?: unknown };
  const isPerson = kind === 'construction_workers' && value !== null && typeof value === 'object';
  return String(isPerson ? name || text || '' : text || value).trim();
}

/** 고를 수 있는 값. 같은 값은 한 번만 나온다. */
export function choicesOf(kind: SavedKind): string[] {
  const saved = savedValues(kind);
  const fromSettings = settings[kind];
  if (!Array.isArray(fromSettings)) return saved;
  const texts = [...fromSettings.map((value) => textOf(kind, value)), ...saved.map((value) => value.trim())];
  return [...new Set(texts.filter(Boolean))];
}

const nameKey = (name: string): string => name.trim().toLowerCase();

/** 시공자마다 지금 화면에서 몇 번 적혔는지 센다. 시공자가 아닌 값은 세지 않아 늘 0 이다. */
export function countOnScreen(kind: SavedKind): (name: string) => number {
  const counts = new Map<string, number>();
  if (kind === 'construction_workers') {
    for (const { value } of document.querySelectorAll<HTMLInputElement>('input[data-field="construction_workers"]')) {
      counts.set(nameKey(value), (counts.get(nameKey(value)) ?? 0) + 1);
    }
  }
  return (name) => counts.get(nameKey(name)) ?? 0;
}

function fillSuggestions(id: string, kind: SavedKind): void {
  const list = document.getElementById(id);
  if (!list) return;
  const count = countOnScreen(kind);
  list.innerHTML = '';
  for (const value of choicesOf(kind).filter(Boolean)) {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = count(value) ? `${value} ${count(value)}` : value;
    list.append(option);
  }
}

/** 시공자를 고치면 이름 옆의 횟수도 달라진다. */
export function refreshWorkerSuggestions(): void {
  fillSuggestions('datalist-construction-workers', 'construction_workers');
}

export function fillAllSuggestions(): void {
  fillSuggestions('datalist-construction-time', 'construction_time');
  fillSuggestions('datalist-drawing-manager', 'drawing_manager');
  refreshWorkerSuggestions();
}

/** 프리랜서는 출고 설정을 볼 수 없다. 틀이 프리랜서에게만 그리는 표시를 보고, 거절당할 요청을 아예 보내지 않는다. */
const mayAskSettings = (): boolean => !document.querySelector('script[data-foms-prefetch-allow]');

/** 출고 설정을 새로 받는다. 연결이 끊겼거나 답이 JSON 이 아니면 거짓이다. */
export async function loadSettings(): Promise<boolean> {
  if (!mayAskSettings()) return true;
  try {
    const reply = await fetch('/api/erp/shipment-settings');
    const data = await reply.json() as SettingsReply | null;
    if (data?.success && data.settings) settings = data.settings;
    return true;
  } catch (error) {
    console.warn('출고 설정을 받지 못했습니다.', error);
    return false;
  }
}
