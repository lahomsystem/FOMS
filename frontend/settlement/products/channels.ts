/** 채널별 제품 구성 막대. 회사 브랜드 칸 안에 네이버 몫을 겹쳐 그린다. */

import { find, make, withStyle } from '../lib/dom';
import { orderedFamilies } from './families';
import { pct, won, wonUnit } from './format';
import { wordOf } from './frame';
import type { Frame } from './frame';
import { BRAND_KEY } from './model';
import type { Basis, Entry } from './model';

const OTHER_COLOR = 'var(--s-pr-general)';
const BRAND_COLOR = 'var(--s-pr-lahom)'; // noqa: FOMS1 — 스타일 파일의 색 이름
const NAVER_COLOR = 'var(--s-pr-naver)';

/** 막대 하나를 그릴 때 쓰는 것. other · brand 는 회사 설정의 칸 이름이다. */
interface Bar { basis: Basis; word: string; other: string; brand: string; tip: Frame['tip'] }

function naverText(percent: number): string {
  return percent < 1 ? '1% 미만' : `${Math.round(percent)}%`;
}

function segment(text: string, percent: number, color: string): HTMLElement {
  return withStyle(make('div', 's-pr-chseg', text), { '--s-pr-pct': `${percent}%`, '--s-pr-c': color });
}

function otherSegment(bar: Bar, amount: number, percent: number): HTMLElement {
  const round = `${Math.round(percent)}%`;
  const text = percent >= 26 ? `${bar.other} ${round}` : percent >= 9 ? round : '';
  const node = segment(text, percent, OTHER_COLOR);
  bar.tip.bind(node, () => ({
    title: `${bar.other} · ${bar.word}`,
    rows: [
      { color: OTHER_COLOR, label: '매출', value: wonUnit(amount) },
      { label: '비중', value: `${percent.toFixed(1)}%` },
    ],
  }));
  return node;
}

/** 브랜드 칸 안의 네이버 몫. inner 는 브랜드 칸 대비, 괄호 숫자는 막대 전체 대비다. */
function naverPart(bar: Bar, amount: number, inner: number, overall: number): HTMLElement {
  const share = `(${naverText(overall)})`;
  const text = overall >= 18 ? `네이버 ${share}` : overall >= 7 ? share : '';
  const node = withStyle(make('span', 's-pr-chseg-inner', text), { '--s-pr-inner': `${inner}%` });
  node.addEventListener('pointermove', (event) => {
    event.stopPropagation();
    bar.tip.show(event.clientX, event.clientY, {
      title: `${bar.brand} 중 네이버 · ${bar.word}`,
      rows: [
        { color: NAVER_COLOR, label: '매출', value: wonUnit(amount) },
        { label: `${bar.brand} 중`, value: `${inner.toFixed(1)}%` },
        { label: '전체 중', value: `${overall.toFixed(1)}%` },
      ],
    });
  });
  return node;
}

function brandSegment(bar: Bar, amount: number, naver: number, percent: number): HTMLElement {
  const round = `${Math.round(percent)}%`;
  const ownText = percent >= 30 ? `${bar.brand} ${round}` : percent >= 10 ? round : '';
  const node = segment('', percent, BRAND_COLOR);
  if (naver > 0) {
    const inner = pct(naver, amount);
    const overall = (percent * inner) / 100;
    const own = make('span', 's-pr-chseg-own', ownText);
    const nested = naverPart(bar, naver, inner, overall);
    if (!nested.textContent && ownText) own.textContent = `${ownText} (네이버 ${naverText(overall)})`;
    node.classList.add('s-pr-chseg--host');
    node.append(own, nested);
  } else {
    node.textContent = ownText;
  }
  bar.tip.bind(node, () => ({
    title: `${bar.brand} · ${bar.word}`,
    rows: [
      { color: BRAND_COLOR, label: '매출', value: wonUnit(amount) },
      { label: '비중', value: `${percent.toFixed(1)}%` },
      ...(naver > 0 ? [{ color: NAVER_COLOR, label: '그중 네이버', value: wonUnit(naver) }] : []),
    ],
  }));
  return node;
}

function channelBar(bar: Bar, sum: Entry): HTMLElement {
  const node = make('div', `s-pr-chbar${bar.basis === 'expected' ? ' s-pr-chbar--plan' : ''}`);
  const brand = sum[BRAND_KEY][bar.basis];
  const other = sum.general[bar.basis];
  const whole = other + brand;
  if (!(whole > 0)) return node;
  const otherPct = pct(other, whole);
  const brandPct = pct(brand, whole);
  if (otherPct > 0) node.append(otherSegment(bar, other, otherPct));
  if (brandPct > 0) {
    node.append(brandSegment(bar, brand, Math.min(sum.naver[bar.basis], brand), brandPct));
  }
  return node;
}

function totalLine(bar: Bar, total: Entry): HTMLElement {
  return make('div', 's-pr-chline s-pr-chline--total', [
    make('b', '', '전체'), channelBar(bar, total), make('span', '', wonUnit(total[bar.basis])),
  ]);
}

function emptyNote(basis: Basis): HTMLElement {
  const hint = basis === 'expected' ? '' : " 위에서 '예상'을 눌러 보세요.";
  return make('div', 's-empty', `이 기간에는 ${wordOf(basis)} 매출이 없습니다.${hint}`);
}

export function renderChannels({ root, model, view, tip }: Frame): void {
  const host = find(root, '[data-products-channels]');
  if (!host) return;
  host.replaceChildren();
  const basis = view.choices.ch;
  if (!(model.total[basis] > 0)) {
    host.append(emptyNote(basis));
    return;
  }
  const { brandLabel = '', otherLabel = '' } = root.dataset;
  const bar: Bar = { basis, word: wordOf(basis), other: otherLabel, brand: brandLabel, tip };
  host.append(totalLine(bar, model.total));
  const { main, rest } = orderedFamilies(model, view.choices.sort);
  for (const family of main.concat(rest)) {
    if (!(family.sum[basis] > 0)) continue;
    const name = make('b', family.isProduct ? '' : 's-pr-muted', family.label);
    name.title = family.label;
    host.append(make('div', 's-pr-chline', [name, channelBar(bar, family.sum), make('span', '', won(family.sum[basis]))]));
  }
}
