// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 도면 마법사 자재 셈 — bom-results. */

const FOLD_AT = 6;
const KIND_NAMES = { ok: '같음', warn: '여유', bad: '다름', todo: '시트에 아직 안 친 칸', extra: '시트에만 있는 줄' };
let showAll = false;

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) { e.className = cls; }
  if (text != null) { e.textContent = text; }
  return e;
}

/** 맞춰 본 결과 → 요약 { text, tone: ok|warn|bad|todo, counts }. hasRows=false 면 시트에 친 자재표가 없다. */
export function summary(res, hasRows) {
  const c = { ok: 0, warn: 0, bad: 0, todo: 0, extra: 0 };
  (res || []).forEach(function (r) { c[r.kind] = (c[r.kind] || 0) + 1; });
  const n = (res || []).length - c.extra;
  if (!hasRows) { return { text: '계산 ' + n + '줄 · 시트에 아직 안 침', tone: 'todo', counts: c }; }
  const parts = [n + '줄 중 ' + c.ok + '줄 같음'];
  if (c.warn) { parts.push('여유 ' + c.warn); }
  if (c.bad) { parts.push('다름 ' + c.bad); }
  if (c.todo) { parts.push('아직 안 침 ' + c.todo); }
  if (c.extra) { parts.push('시트에만 ' + c.extra); }
  const tone = c.bad ? 'bad' : (c.warn ? 'warn' : ((c.todo || c.extra) ? 'todo' : 'ok'));
  return { text: parts.join(' · '), tone: tone, counts: c };
}

function resRow(list, r, label) {
  const sub = r.sec === '손잡이';   // 'ㄴ피닉스바 2EA' 는 바로 위 문 줄에 딸린 줄
  const row = list.appendChild(el('div', 'dws-calc-res' + (sub ? ' dws-calc-res-sub' : '') + (r.kind === 'extra' ? ' dws-calc-res-extra' : '')));
  row.appendChild(el('span', 'dws-calc-sec-name', label));
  row.appendChild(el('span', 'dws-calc-val', r.text));
  const chip = row.appendChild(el('span', 'dws-calc-chip dws-calc-chip-' + r.kind, r.note));
  chip.title = KIND_NAMES[r.kind] || '';
}

/** 칸 맨 위 '계산 결과'. rows = C.parseBom(시트 글자). refocus 는 '더 보기'·'접기'를 눌러 다시 그릴 때만. */
export function renderTop(host, lines, rows, C, refocus) {
  const keep = host.scrollTop || 0;
  host.textContent = '';
  const head = host.appendChild(el('div', 'dws-calc-top-head'));
  head.appendChild(el('strong', 'dws-calc-top-title', '계산 결과'));
  if (!(lines || []).some(function (l) { return !l.head; })) {
    host.appendChild(el('p', 'dws-calc-empty', '아래에 치수와 모듈을 넣으면 계산이 나옵니다.'));   // 아래 묶음 이름(제품·치수 · 모듈) 그대로, 340px 한 줄
    return;
  }
  const res = C.compare(lines, rows);
  const sum = summary(res, rows.length > 0);
  head.appendChild(el('span', 'dws-calc-score dws-calc-chip dws-calc-chip-' + sum.tone, sum.text));
  if (rows.orphans) {
    host.appendChild(el('p', 'dws-calc-hint', '머리글 없이 친 줄 ' + rows.orphans + '개는 맞춰 보지 못했습니다. [DOOR] 같은 머리글과 한 글자 상자에 써 주세요.'));
  }
  const list = host.appendChild(el('div', 'dws-calc-res-list'));
  let hidden = 0, hiddenBad = 0, prev = null;
  res.forEach(function (r, i) {
    if (!showAll && i >= FOLD_AT) {
      hidden += 1;
      if (r.kind === 'bad' || r.kind === 'warn') { hiddenBad += 1; }
      return;
    }
    const sub = r.sec === '손잡이';
    resRow(list, r, (sub || r.sec === prev) ? '' : r.sec);
    if (!sub) { prev = r.sec; }
  });
  if (res.length > FOLD_AT) {
    const more = host.appendChild(el('button', 'dws-calc-more',
      showAll ? '접기' : '더 보기(' + hidden + '줄' + (hiddenBad ? ' · 다름 ' + hiddenBad : '') + ')'));
    more.type = 'button';
    more.setAttribute('aria-expanded', String(showAll));
    more.addEventListener('click', function () {
      showAll = !showAll;
      renderTop(host, lines, rows, C, true);
    });
    if (refocus) {
      // 다시 그린 단추로 포커스를 옮기되 칸은 내리지 않는다 — 1366×657 에서 '더 보기' 뒤 '접기' 단추를 보이려고 칸이
      // 86px 내려가 제목·요약 칩·첫 줄(SR)이 머리 줄 밑에 숨었다(실화면 QA 2026-10-25 V2).
      try { more.focus({ preventScroll: true }); } catch (_) { more.focus(); }
    }
  }
  if (!rows.length) {
    host.appendChild(el('p', 'dws-calc-hint', '시트의 [SR]·[DOOR] 같은 머리글 아래에 줄을 치면 줄마다 맞춰 봅니다.'));
  }
  // 다시 그려도 보던 자리 그대로(펼침·입력마다 칸이 튀지 않게). 접을 때만 맨 위로 — 펼친 채 내려간 자리에 남으면
  // 제목·요약 칩이 가려진다(실화면 QA 2026-10-25).
  host.scrollTop = (refocus && !showAll) ? 0 : keep;
}

function whyRow(host, text, why) {
  const row = host.appendChild(el('div', 'dws-calc-line'));
  row.appendChild(el('span', 'dws-calc-val', text));
  row.appendChild(el('span', 'dws-calc-why', why));
}

/** 접힌 묶음 '계산식 보기' — 줄마다 어떻게 셈했는지(규칙 이름이 붙은 숫자). */
export function renderWhy(host, lines) {
  host.textContent = '';
  if (!lines.length) { host.appendChild(el('p', 'dws-calc-empty', '계산이 나오면 줄마다 계산식을 보여 줍니다.')); return; }
  lines.forEach(function (l) {
    if (l.head) { host.appendChild(el('div', 'dws-calc-head-line', '[' + l.head + ']')); return; }
    whyRow(host, l.text, l.why);
    if (l.ea) { whyRow(host, 'ㄴ피닉스바 ' + l.ea + 'EA', '문 ' + l.q + '짝 ÷ 2 올림'); }
  });
}
