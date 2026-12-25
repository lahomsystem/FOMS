/** 승인 대기 — 지금 지식 글과 저장할 글을 견준다(③ 편집 칸에 처음 넣는 글 · 바뀌는 곳). */

export interface Part {
  kind: 'same' | 'del' | 'add';
  text: string;
}

const CARD_HEAD = /^(승인된 규칙과 다름|어긋남 — .*)$/;
const CLASH = /^어긋남 — 회사 지식 「([\s\S]+)」 ↔ 직원 「/;

function flat(text: string): string { return String(text || '').replace(/\s+/g, ' ').trim(); }

/** 지금 글에서 어긋난 구절이 든 문장과 바깥 글에 이미 있는 문장을 뺀 나머지. */
function keepSentences(now: string, phrase: string, said: string): { rest: string; found: boolean } {
  const parts = now.split(/([.!?]\s+)/);
  const kept: string[] = [];
  let found = false;
  for (let i = 0; i < parts.length; i += 2) {
    const one = parts[i]! + (parts[i + 1] || '');
    if (phrase && flat(one).indexOf(phrase) >= 0) { found = true; continue; }
    if (flat(one) && said.indexOf(flat(one)) >= 0) continue;  // 바깥 글에 이미 있는 문장 — 두 번 넣지 않는다
    kept.push(one);
  }
  return { rest: kept.join('').trim(), found };
}

/**
 * ③ '바깥 글이 맞아요' 칸에 처음 넣는 글 — {text, mixed}. 바깥 글(카드 머리줄은 뺀다)이 지금 지식 글을 품으면 바깥 글 그대로.
 * 아니면 지금 글에서 어긋난 구절이 든 문장과 바깥 글에 이미 있는 문장을 빼고 바깥 글을 뒤에 붙인다(다른 내용은 잃지 않게). 어긋난 구절을 못
 * 찾으면 지금 글을 다 두고 붙인다 — mixed = 사람이 틀린 옛 문장을 지워야 한다.
 */
export function outsideDraft(sentence: string | null | undefined,
                             current: string | null | undefined): { text: string; mixed: boolean } {
  const lines = String(sentence || '').split(/\n/);
  const body = lines.filter(function (line) { return !CARD_HEAD.test(line.trim()); }).join(String.fromCharCode(10)).trim();
  const now = String(current || '').trim();
  if (!body || !now || flat(body).indexOf(flat(now)) >= 0) return { text: body || now, mixed: false };
  const hit = CLASH.exec(lines[0]!.trim());
  const left = keepSentences(now, hit ? flat(hit[1]!) : '', flat(body));
  return { text: (left.rest ? left.rest + ' ' : '') + body, mixed: !left.found };
}

/** 바뀌는 곳 셈의 한도 — 앞뒤 같은 조각을 뗀 가운데가 이보다 길면 '통째로 바뀜'(빠짐 하나 + 들어감 하나)으로 본다. */
export const DIFF_MAX = 600;

/** 낱말 조각 — 빈칸 · 줄 바꿈도 한 조각으로 남긴다(조각을 이으면 원래 글 그대로). */
function words(text: string | null | undefined): string[] {
  return String(text || '').split(/(\s+)/).filter(function (t) { return t !== ''; });
}

function put(out: Part[], kind: Part['kind'], text: string): void {
  if (!text) return;
  const last = out[out.length - 1];
  if (last && last.kind === kind) last.text += text; else out.push({ kind, text });
}

function lcsCell(a: string[], b: string[], len: number[][], i: number, j: number): number {
  if (i === a.length || j === b.length) return 0;
  // 빈칸 조각은 거의 0 으로 센다 — 1 로 세면 빈칸이 많이 겹치는 쪽을 골라 옮긴 문장이 '빠짐 + 들어감'으로 두 번 보인다
  if (a[i] === b[j]) return len[i + 1]![j + 1]! + (/\S/.test(a[i]!) ? 1 : 0.001);
  return Math.max(len[i + 1]![j]!, len[i]![j + 1]!);
}

function lcsTable(a: string[], b: string[]): number[][] {
  const len: number[][] = [];
  for (let i = a.length; i >= 0; i -= 1) {
    len[i] = [];
    for (let j = b.length; j >= 0; j -= 1) len[i]![j] = lcsCell(a, b, len, i, j);
  }
  return len;
}

/** 가운데 조각 — 가장 긴 같은 줄(LCS)로 같음 · 빠짐 · 들어감을 조각마다 가른다. */
function middle(a: string[], b: string[]): Part[] {
  const n = a.length, m = b.length, out: Part[] = [];
  if (n > DIFF_MAX || m > DIFF_MAX) return [{ kind: 'del', text: a.join('') }, { kind: 'add', text: b.join('') }];
  const len = lcsTable(a, b);
  for (let i = 0, j = 0; i < n || j < m;) {
    if (i < n && j < m && a[i] === b[j]) { out.push({ kind: 'same', text: a[i]! }); i += 1; j += 1; }
    else if (j >= m || (i < n && len[i + 1]![j]! >= len[i]![j + 1]!)) { out.push({ kind: 'del', text: a[i]! }); i += 1; }
    else { out.push({ kind: 'add', text: b[j]! }); j += 1; }
  }
  return out;
}

/** 바뀐 낱말 사이에 낀 빈칸인가. */
function isGap(op: Part, next: Part | undefined, pending: boolean): boolean {
  return op.kind === 'same' && !/\S/.test(op.text) && pending && !!next && next.kind !== 'same';
}

/** 조각을 덩어리로 묶는다 — 바뀐 낱말 사이의 빈칸은 바뀐 쪽에 넣는다. */
function joinParts(ops: Part[]): Part[] {
  const out: Part[] = [];
  let del = '', add = '';
  ops.forEach(function (op, k) {
    const gap = isGap(op, ops[k + 1], !!(del || add));
    if (op.kind === 'del' || gap) del += op.text;
    if (op.kind === 'add' || gap) add += op.text;
    if (op.kind === 'same' && !gap) { put(out, 'del', del); put(out, 'add', add); del = ''; add = ''; put(out, 'same', op.text); }
  });
  put(out, 'del', del);
  put(out, 'add', add);
  return out;
}

/**
 * 바뀌는 곳 — 지금 글(before)과 저장할 글(after)을 낱말로 견줘 [{kind: 'same'|'del'|'add', text}]. 바뀐 낱말 사이의 빈칸은
 * 바뀐 쪽에 넣어 한 덩어리(빠짐 하나 + 들어감 하나)로 묶는다 — 'del' 을 뺀 조각을 이으면 after, 'add' 를 뺀 조각을 이으면 before.
 */
export function textDiff(before: string | null | undefined, after: string | null | undefined): Part[] {
  const a = words(before), b = words(after);
  let head = 0, tail = 0;
  while (head < a.length && head < b.length && a[head] === b[head]) head += 1;
  while (tail < a.length - head && tail < b.length - head && a[a.length - 1 - tail] === b[b.length - 1 - tail]) tail += 1;
  const ops: Part[] = [{ kind: 'same', text: a.slice(0, head).join('') }];
  return joinParts(ops.concat(middle(a.slice(head, a.length - tail), b.slice(head, b.length - tail)),
                              [{ kind: 'same', text: a.slice(a.length - tail).join('') }]));
}
