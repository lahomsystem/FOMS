/** 마법사 템플릿을 서버처럼 그린다. Jinja 가운데 이 템플릿이 쓰는 만큼만 안다. */
import { readFileSync } from 'node:fs';
import type { WizardConfig } from '../../../frontend/drawing_wizard/core/types';

export interface PageValues { wizard_ui: 'v1' | 'v2'; can_save: boolean; wizard_config: WizardConfig }

export interface WizardPage {
  html: string;
  /** 화면이 싣는 도면 스크립트. 싣는 차례 그대로다. */
  scripts: string[];
}

const TAG = /(\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\}|\{#[\s\S]*?#\})/;
const DRAWING_SCRIPT = /<script[^>]*src="\/static\/(js\/drawing\/[^"]+)"/g;

/** `wizard_config.save_send.hotfix_stage` 처럼 점으로 이은 이름의 값. */
function valueOf(path: string, values: PageValues): unknown {
  return path.split('.').reduce<unknown>((found, key) => (found as Record<string, unknown> | null | undefined)?.[key], values);
}

/** `not 가 and 나 == '다'` 꼴의 조건. 견줄 옛 화면을 그리므로 구역 스위치는 모두 꺼진 것으로 본다. */
function holds(condition: string, values: PageValues): boolean {
  return condition.split(' and ').every((part) => {
    if (/^area_is_new\('\w+'\)$/.test(part.trim())) return false;
    const [, not, path, sign, text] = /^(not )?([\w.]+)(?: (==|!=) '(\w+)')?$/.exec(part.trim()) ?? [];
    if (!path) throw new Error(`모르는 조건입니다: ${part}`);
    const value = valueOf(path, values);
    const true_ = sign ? (value === text) === (sign === '==') : Boolean(value);
    return true_ !== Boolean(not);
  });
}

function printed(expression: string, values: PageValues): string {
  const asset = /^asset_url\('([^']+)'\)$/.exec(expression);
  if (asset) return `/static/${asset[1]}`;
  if (expression === 'wizard_config|tojson') return JSON.stringify(values.wizard_config).replace(/</g, '\\u003c');
  if (expression.endsWith('|tojson')) return JSON.stringify(values.wizard_config.factory?.by_sheet ?? {});
  if (expression === 'order.id') return String(values.wizard_config.order_id);
  return expression === 'customer_name' ? 'CLAUDE-TEST-손님' : String(valueOf(expression, values));
}

/** 다른 화면과 함께 쓰는 조각(모양 · 보안 값)은 마법사 스크립트가 보지 않아 뺀다. */
function included(name: string, values: PageValues): string {
  return name.startsWith('drawing/') ? render(readFileSync(`templates/${name}`, 'utf8'), values) : '';
}

function render(template: string, values: PageValues): string {
  const shown: boolean[] = [];
  return template.split(TAG).map((piece) => {
    const word = piece.startsWith('{%') ? piece.slice(2, -2).replace(/^-|-$/g, '').trim() : '';
    if (word.startsWith('if ')) shown.push(holds(word.slice(3), values));
    else if (word === 'else') shown.push(!shown.pop());
    else if (word === 'endif') shown.pop();
    else if (piece.startsWith('{#') || shown.includes(false)) return '';
    else if (word.startsWith('include ')) return included(word.slice(9, -1), values);
    else if (word) throw new Error(`모르는 Jinja 태그입니다: ${word}`);
    else return piece.startsWith('{{') ? printed(piece.slice(2, -2).trim(), values) : piece;
    return '';
  }).join('');
}

/** 화면 몸통의 HTML 과 스크립트 차례. 스크립트는 몸통에서 떼어 낸다. */
export function wizardPage(values: PageValues): WizardPage {
  const text = render(readFileSync('templates/drawing/wizard.html', 'utf8'), values);
  const body = text.slice(text.indexOf('<body>') + 6, text.lastIndexOf('</body>'));
  return {
    html: body.replace(/<script[^>]*src=[^>]*><\/script>/g, ''),
    scripts: Array.from(body.matchAll(DRAWING_SCRIPT), (found) => found[1]!),
  };
}
