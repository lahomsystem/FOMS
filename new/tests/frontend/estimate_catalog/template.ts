/** 옛 제품 설정 템플릿의 본문을 시험 자료로 그린다. 그 파일이 쓰는 문법만 자바스크립트로 바꿔 돌린다. */
import { readFileSync } from 'node:fs';
import type { CatalogCategory, CatalogProduct } from '../../../frontend/estimate_catalog/page-data';

const TEMPLATE = 'templates/wdcalculator/product_settings.html';
export const MISSING_URL = '/missing-products';

export interface PageValues {
  products: CatalogProduct[];
  categories: CatalogCategory[];
  notes: CatalogCategory[];
  presets: Record<string, unknown>;
  admin: boolean;
}

const escape = (text: string) => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&#34;').replace(/'/g, '&#39;');
const TOOLS = {
  show: (value: unknown) => (value === null ? 'None' : escape(String(value ?? ''))),
  comma: (value: number) => value.toLocaleString('en-US'),
  json: (value: unknown) => JSON.stringify(value).replace(/</g, '\\u003c').replace(/>/g, '\\u003e').replace(/&/g, '\\u0026').replace(/'/g, '\\u0027'),
  /** 파이썬에서는 빈 목록도 거짓이다. */
  filled: (list?: unknown[] | null) => Boolean(list?.length),
};

function expression(text: string): string {
  const made = text
    .replace(/\((\w+)\|default\([^)]*\)\)/g, '$1')
    .replace(/"\{:,\}"\.format\(([^)|]+)(\|int)?\)/g, 'comma($1)')
    .replace(/([\w.]+)\|length/g, '$1.length')
    .replace(/ and /g, ' && ').replace(/ == /g, ' === ');
  const [, yes, asked, no] = /^(.+) if (.+) else (.+)$/.exec(made) ?? [];
  return asked ? `(${asked}) ? ${yes} : ${no}` : made;
}

function statement(text: string): string {
  const [word = '', ...rest] = text.split(' ');
  const tail = rest.join(' ');
  if (word === 'for') {
    const [, name, list, only = 'true'] = /^(\w+) in ([\w.]+)(?: if (.+))?$/.exec(tail)!;
    return `for (const [index0, ${name}] of ${list}.entries()) { const loop = { index0 }; if (!(${only})) continue;`;
  }
  const asked = () => expression(tail.replace(/\b(products|categories|notes_categories|category\.options)\b(?!\|)/g, 'filled($1)'));
  if (word === 'if') return `if (${asked()}) {`;
  if (word === 'elif') return `} else if (${asked()}) {`;
  if (word === 'else') return '} else {';
  if (word === 'set') return tail.includes('namespace') ? 'const ns = { global_index: 0 };' : `${tail};`;
  return '}';
}

function compile(): string {
  const source = readFileSync(TEMPLATE, 'utf8').replace(/\r\n/g, '\n');
  const body = /\{% block content %\}([\s\S]*?)\{% endblock %\}/.exec(source)![1]!.replace(/<script src=[^>]*><\/script>/g, '');
  const lines = body.split(/(\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\})/).map((piece) => {
    const inside = piece.slice(2, -2).trim();
    if (piece.startsWith('{%')) return statement(inside);
    if (!piece.startsWith('{{')) return `out += ${JSON.stringify(piece)};`;
    if (inside.startsWith('url_for')) return `out += ${JSON.stringify(inside.includes('missing_products') ? MISSING_URL : '#')};`;
    if (inside.endsWith('|tojson')) return `out += json(${expression(inside.slice(0, -'|tojson'.length))});`;
    return `out += show(${expression(inside)});`;
  });
  return `let out = '';\n${lines.join('\n')}\nreturn out;`;
}

export function renderSettings({ products, categories, notes, presets, admin }: PageValues): string {
  const names = {
    ...TOOLS, products, categories, notes_categories: notes, spec_field_presets: presets,
    current_user: { role: admin ? 'ADMIN' : 'STAFF' },
  };
  return new Function(...Object.keys(names), compile())(...Object.values(names));
}
