/** 날짜 판을 그린다. 단계의 색은 클래스(`st-…`)로 정한다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { compute, pickList, saveState, type Board, type State } from './board-data';
import { colOf, colRows, diff, isDone, md, NEXT, ORDER, parse, ST, type Meta, type Row, type Stage } from './board-row';

/** 판 하나가 들고 있는 것. */
export interface Context {
  meta: Meta;
  all: Row[];
  S: State;
}

const DAY_TITLES: Record<string, string> = { later: '다음 주 뒤', none: '시공일 미정' };
const WEEKEND_TITLES: Record<string, string> = { we0: '이번 주 주말', we1: '다음 주 주말' };

/** 우리 서버 안의 주소만 쓴다. */
export function safeUrl(u: string): string {
  const s = String(u || '');
  return s.charAt(0) === '/' && s.charAt(1) !== '/' ? s : '#';
}

function stCls(st: Stage): string { return 'st-' + ST[st].k; }

function dayOr(day: Date | null, blank: string): string { return day ? md(day) : blank; }

function dlChip(r: Row, today: Date): Html {
  if (!r.dlD) return html`<span class="tag t-ok">시공일 미정</span>`;
  const n = diff(r.dlD, today);
  if (r.st === 'TRANSFERRED' && n >= 0) return html`<span class="muted">마감 ${md(r.dlD)}</span>`;
  if (n < 0) return html`<span class="tag t-late">마감 지남 · ${md(r.dlD)}</span>`;
  if (n === 0) return html`<span class="tag t-late">오늘 마감</span>`;
  if (n === 1) return html`<span class="tag t-soon">내일 마감</span>`;
  if (n <= 3) return html`<span class="tag t-soon">마감 ${md(r.dlD)}</span>`;
  return html`<span class="muted">마감 ${md(r.dlD)}</span>`;
}

function flags(r: Row): Html[] {
  const tags: Html[] = [];
  if (r.as) tags.push(html`<span class="tag t-as">AS ${r.r}</span>`);
  if (r.lateFlag) tags.push(html`<span class="tag t-late">지연</span>`);
  if (r.pend && !r.as) tags.push(html`<span class="tag t-pend">보낼 도면 ${Number(r.pend)}장</span>`);
  if (r.u) tags.push(html`<span class="tag t-unread">미확인 ${Number(r.u)}건</span>`);
  if (r.chg) tags.push(html`<span class="tag t-chg">주문변경</span>`);
  return tags;
}

/** 판에 놓인 날. 시공일이 아닌 날에 놓였으면 어떤 날인지 적고, 상차일이면 시공일도 함께 적는다. */
function cdText(r: Row): string {
  if (r.cd && r.sk === '상차') return `상차 ${md(r.cd)} · 시공 ${dayOr(r.bdD, '미정')}`;
  if (r.cd && r.sk === '희망일') return `희망일 ${md(r.cd)}`;
  const name = r.as ? 'AS 방문' : '시공';
  if (r.cd) return `${name} ${md(r.cd)}`;
  return r.as ? 'AS 방문 미정' : '시공일 미정';
}

/** 오른쪽 칸의 날짜 줄. 상차일이나 희망일이면 시공일 위에 한 줄을 더 적는다. */
function dayDl(r: Row): Html {
  const day = dayOr(r.cd, '미정');
  if (r.as) return html`<dt>AS 방문</dt><dd>${day}</dd>`;
  if (!r.sk) return html`<dt>시공일</dt><dd>${day}</dd>`;
  return html`<dt>${r.sk === '상차' ? '상차일' : '희망일'}</dt><dd>${day}</dd>
    <dt>시공일</dt><dd>${dayOr(r.bdD, '미정')}</dd>`;
}

function nextText(r: Row): string {
  if (r.as) return r.st === 'TRANSFERRED' ? 'AS 확인 기다림 · ' + r.r : 'AS 도면 그리기 · ' + r.r;
  if (r.st === 'IN_PROGRESS' && r.pend) return '저장해 둔 도면 ' + Number(r.pend) + '장을 영업에게 보내 주세요';
  if (r.st === 'RETURNED' && r.pend) return NEXT.RETURNED + ' · 보낼 도면 ' + Number(r.pend) + '장';
  return NEXT[r.st];
}

/** 제 일을 여는 단추. 최종 도면을 다 올린 뒤에도 고칠 수 있게 단추를 하나 더 둔다. */
function workHtml(r: Row, url: string, id: number): Html {
  const s = ST[r.st];
  let label = s.btn;
  if (r.st === 'RETURNED' && !r.u) label = '도면 전달';
  if (r.st === 'IN_PROGRESS' && r.as) label = 'AS 도면 전달';
  const fix = r.st === 'READY'
    ? html`<a class="act ghost" href="${url}" data-a="${id}" data-fix-final>최종 도면 고치기</a>` : NOTHING;
  return html`<a class="act ${s.cls}" href="${url}" data-a="${id}">${label}</a>${fix}`;
}

function actHtml(r: Row, meta: Meta): Html {
  const url = safeUrl(r.url);
  const id = Number(r.id);
  if (meta.role === 'SALES') return html`<a class="act" href="${url}" data-a="${id}">상세 보기</a>`;
  if (r.free && meta.can_assign) {
    return html`<button type="button" class="act wait" data-assign="${id}">도면 담당자 지정</button>`;
  }
  if (r.mine || r.act) return workHtml(r, url, id);
  return html`<a class="act ghost" href="${url}" data-a="${id}">작업 열기</a>`;
}

/** 단계마다의 비율을 색 막대로 보인다. 폭은 그린 뒤에 `data-w` 를 보고 넣는다. */
function barHtml(list: Row[]): Html[] {
  return ORDER.map((st) => {
    const n = list.filter((r) => colOf(r) === st).length;
    return n ? html`<i class="${stCls(st)}" data-w="${(n * 100 / list.length).toFixed(2)}"></i>` : NOTHING;
  });
}

function countTag(cls: string, name: string, n: number): Html {
  return n ? html`<span class="tag ${cls}">${name} ${n}</span>` : NOTHING;
}

function tile(S: State, id: string, title: string, list: Row[], cls: string, extraHead = NOTHING): Html {
  const mine = list.filter((r) => r.mine || r.free).length;
  const unread = list.filter((r) => r.u).length;
  const chg = list.filter((r) => r.chg).length;
  return html`<button type="button" class="b3-tile ${cls}" data-day="${id}" aria-pressed="${String(S.day === id)}">
    <span class="b3-th"><span>${title}</span>${extraHead}</span>
    <span class="b3-n">${list.length}<small>건</small></span>
    <span class="b3-bar" aria-hidden="true">${barHtml(list)}</span>
    <span class="b3-meta">${countTag('b3-tag-me', '내 일', mine)}${countTag('t-unread', '미확인', unread)}${countTag('t-chg', '변경', chg)}</span></button>`;
}

function lateTitle(S: State): string { return S.key === 'dl' ? '마감 지남' : '시공일 지남'; }

function weekHtml(S: State, c: Board, w: Board['weeks'][number]): Html {
  const tiles = w.tiles.map((t) => {
    if (t.off) {
      return html`<div class="b3-tile off"><span class="b3-th"><span>${md(t.date)}</span><span class="hol">쉬는 날</span></span></div>`;
    }
    return tile(S, t.id, md(t.date), c.dayRows(t.id), t.past ? 'past' : '', t.today ? html`<span class="tdy">오늘</span>` : NOTHING);
  });
  return html`${tiles}${w.weekend.show ? tile(S, w.weekend.id, '주말', w.weekend.list, '') : NOTHING}`;
}

function stripHtml(S: State, c: Board): Html {
  const [thisWeek, nextWeek] = c.weeks;
  return html`${tile(S, 'late', lateTitle(S), c.lateRows, 'late side')}
    <span class="b4-sep">이번 주</span>${weekHtml(S, c, thisWeek!)}
    <span class="b4-sep">다음 주</span>${weekHtml(S, c, nextWeek!)}
    <span class="b4-sep">그 뒤</span>${tile(S, 'later', '다음 주 뒤', c.laterRows, 'side')}${tile(S, 'none', '시공일 미정', c.noneRows, 'side')}`;
}

function dayTitle(S: State, c: Board): string {
  if (S.day === 'late') return lateTitle(S);
  const title = DAY_TITLES[S.day];
  if (title) return title;
  const tail = S.key === 'dl' ? ' 도면 마감' : ' 시공';
  const weekend = WEEKEND_TITLES[S.day];
  if (weekend) return weekend + tail;
  return dayOr(parse(S.day), '') + (S.day === c.todayIso ? ' 오늘' : '') + tail;
}

/** 카드의 둘째 줄 앞부분. 확정 대기는 영업 차례이므로 영업 담당을 앞에 적는다. 시공일로 볼 때는 이미 그 날 칸에 있어 놓인 날을 적지 않는다. */
function l2Head(S: State, r: Row, done: boolean): Html {
  const when = S.key === 'dl' || done ? cdText(r) : '';
  if (r.st === 'TRANSFERRED') {
    return html`<span class="b4-sales">영업 ${r.sales || '미지정'}</span>${when ? ' · ' + when : ''}`;
  }
  return html`${when || '마감 ' + dayOr(r.dlD, '-')}`;
}

function cardHtml(S: State, r: Row): Html {
  const done = isDone(r);
  const ready = r.st === 'READY' ? html`<span class="tag t-rdy">넘길 준비 됨</span>` : NOTHING;
  const mine = r.mine ? html`<span class="tag b3-tag-me">내 일</span>` : NOTHING;
  return html`<button type="button" class="b4-card${r.mine ? ' mine' : ''}${done ? ' done' : ''}" data-o4="${Number(r.id)}" aria-pressed="${String(S.sel === r.id)}">
    <span class="l1"><span class="nm">${r.c}</span><span class="muted">#${Number(r.id)}</span>${ready}${mine}${flags(r)}</span>
    <span class="l2">${l2Head(S, r, done)} · 도면 ${r.dr || '미지정'}</span></button>`;
}

function columnHtml(S: State, st: Stage, rows: Row[]): Html {
  const cards = rows.length ? rows.map((r) => cardHtml(S, r)) : html`<div class="b4-empty">이 날은 없어요</div>`;
  return html`<section class="b4-col ${stCls(st)}">
    <div class="b4-colh"><span class="t">${ST[st].label}<b>${rows.length}</b></span><span class="who">${ST[st].who}</span></div>
    <div class="b4-colb">${cards}</div></section>`;
}

function boardHtml(S: State, list: Row[]): Html {
  return html`${ORDER.filter((st) => !S.hide[st]).map((st) => columnHtml(S, st, colRows(list, st)))}`;
}

function nameHtml(r: Row): Html { return html`<h3>${r.c} <span class="muted">#${Number(r.id)}</span></h3>`; }

/** 생산으로 넘긴 주문의 오른쪽 칸. 도면팀 일이 끝나 읽기만 한다. */
function paneDoneHtml(r: Row, meta: Meta): Html {
  const ho = parse(r.ho);
  return html`<div><span class="b4-badge">${ST[r.st].label}</span></div>
    ${nameHtml(r)}<div class="next">${NEXT[r.st]}</div>
    <dl>${dayDl(r)}<dt>도면 담당</dt><dd>${r.dr || '미지정'}</dd>
    <dt>영업</dt><dd>${r.sales || '-'}</dd>
    ${ho ? html`<dt>생산 넘긴 날</dt><dd>${md(ho)}</dd>` : NOTHING}</dl>${actHtml(r, meta)}
    <button type="button" class="plink" data-b4-prodonly>생산 중 주문만 보기</button>
    <p class="dmsg" data-b4-dmsg aria-live="polite"></p>`;
}

function paneHtml(r: Row, meta: Meta, today: Date): Html {
  if (isDone(r)) return paneDoneHtml(r, meta);
  const f = flags(r);
  return html`<div><span class="b4-badge">${ST[r.st].label}</span>${r.mine ? html` <span class="tag t-ok">내 할 일</span>` : NOTHING}</div>
    ${nameHtml(r)}<div class="next">다음 할 일 · ${nextText(r)}</div>
    <dl>${dayDl(r)}<dt>도면 마감</dt><dd>${dlChip(r, today)}</dd>
    <dt>도면 담당</dt><dd>${r.dr || html`<b>미지정</b>`}</dd>
    <dt>영업</dt><dd>${r.sales || '-'}</dd>
    ${r.r ? html`<dt>회차 · 파일</dt><dd>${r.r} · ${Number(r.f)}건</dd>` : NOTHING}
    ${f.length ? html`<dt>알림</dt><dd class="flags">${f}</dd>` : NOTHING}</dl>${actHtml(r, meta)}
    <p class="dmsg" data-b4-dmsg aria-live="polite"></p>`;
}

function setPressed(el: Element | null, on: boolean): void { if (el) el.setAttribute('aria-pressed', on ? 'true' : 'false'); }

/** 위 줄의 단추와 숫자. */
function paintTop(root: HTMLElement, { S, meta }: Context, c: Board): void {
  setPressed(root.querySelector('[data-b4-mine]'), S.mine);
  root.querySelectorAll('[data-st2]').forEach((b) => { setPressed(b, !S.hide[b.getAttribute('data-st2')!]); });
  root.querySelectorAll('[data-b4-n]').forEach((b) => {
    const st = b.getAttribute('data-b4-n')!;
    b.textContent = String((st === 'PRODUCTION' ? Number(meta.production_count) : c.counts[st]) || 0);
  });
  root.querySelectorAll('.seg [data-k]').forEach((b) => { setPressed(b, b.getAttribute('data-k') === S.key); });
}

function paintStrip(root: HTMLElement, S: State, c: Board): void {
  const strip = root.querySelector('[data-b4-strip]');
  if (strip) setHtml(strip, stripHtml(S, c));
  root.querySelectorAll<HTMLElement>('[data-w]').forEach((i) => { i.style.setProperty('width', i.getAttribute('data-w') + '%'); });
}

function paintPane(root: HTMLElement, { S, meta, all }: Context, today: Date): void {
  const pane = root.querySelector('[data-b4-pane]');
  if (!pane) return;
  const r = all.filter((x) => x.id === S.sel).pop();
  if (!r) {
    pane.className = 'b4-pane';
    pane.removeAttribute('aria-label');
    setHtml(pane, html`<p class="hint">이 날에 고를 주문이 없어요. 위 날짜 줄에서 다른 날을 눌러 보세요.</p>`);
    return;
  }
  pane.className = 'b4-pane ' + stCls(r.st);
  pane.setAttribute('aria-label', '주문 ' + Number(r.id));
  setHtml(pane, paneHtml(r, meta, today));
}

/** 판 전체를 다시 그린다. 글을 치는 동안 커서가 사라지지 않게 찾는 칸은 건드리지 않는다. */
export function render(root: HTMLElement, ctx: Context): void {
  const { S } = ctx;
  const c = compute(S, ctx.all, ctx.meta);
  const pick = pickList(S, c);
  saveState(S);
  paintTop(root, ctx, c);
  paintStrip(root, S, c);
  const title = root.querySelector('[data-b4-title]');
  if (title) title.textContent = dayTitle(S, c) + ' · ' + pick.all + '건';
  setPressed(root.querySelector('[data-b3mine]'), S.b3mine);
  const mineN = root.querySelector('[data-b4-mine-n]');
  if (mineN) mineN.textContent = String(pick.mineN);
  const board = root.querySelector('[data-b4-board]');
  if (board) setHtml(board, boardHtml(S, pick.list));
  paintPane(root, ctx, c.today);
}
