/** 나누어 다시 쓴 함수가 옛 함수와 같은 값을 내는지, 값을 섞어 가며 견준다. */
import { describe, expect, it } from 'vitest';
import type { Card, Change, Display, FieldValue, Item, LinkView } from '../../../frontend/knowledge/lib/types';
import { mapElements, mapStyle, type TypeMap } from '../../../frontend/knowledge/ontology/map-elements';
import { problemLine } from '../../../frontend/knowledge/shell/problem';
import { applyBody, changedAfter, summary, touchText, valueText } from '../../../frontend/knowledge/shell/review-view';
import { badges } from '../../../frontend/knowledge/shell/view';
import { oldFunctions, Picker } from './old-screen';

const view = oldFunctions('FOMS_BRAIN_VIEW', 'brain-view.js');
const review = oldFunctions('FOMS_BRAIN_REVIEW', 'brain-review-view.js');

const TIMES = 400;
const DISPLAY: Display = {
  types: { door: { label: '문짝', color: '#111', icon: 'a' }, rule: { label: '규칙', color: '#222', icon: 'b' } },
  links: { applies: { label: '적용', color: '#333', out: '적용 대상', in: '적용됨' }, bare: { label: '이름만', color: '#444', out: '', in: '' } },
  statuses: { draft: '초안', retired: '사용 중지' }, confidences: { confirmed: '확정', guess: '추정' }, grades: { A: '낮음' },
  visibilities: { all: '모두' }, ops: { create: '추가', update: '수정', link: '연결 추가' },
  fields: { text: '내용', name: '이름', 'attrs.size': '크기', risk_grade: '위험 등급' },
  choices: { side: { left: '왼쪽', right: '오른쪽' }, 'attrs.size': { big: '큰 것' } },
};
const VALUES: FieldValue[] = [
  null, undefined, '', 0, 7, 1.5, true, false, 'left', 'left · right', 'left · 모름', 'draft', 'confirmed', 'A', 'all', 'constructor',
  [], ['left'], ['left', 'x', 'toString'], {}, { a: 1, b: 2 }];
const FIELDS = ['side', 'text', 'name', 'status', 'confidence', 'risk_grade', 'visibility', 'attrs.size', 'constructor', 'none'];
const DISPLAYS: Display[] = [DISPLAY, {}];

function repeat(check: (pick: Picker) => void): void {
  for (let seed = 1; seed <= TIMES; seed += 1) check(new Picker(seed * 7919));
}

describe('제안을 글로 바꾸기', () => {
  it('칸 값의 글이 같다', () => {
    for (const display of DISPLAYS) for (const field of FIELDS.slice(0, 8)) for (const value of VALUES) for (const unit of [null, 'mm']) {
      expect(valueText(field, value, display, unit)).toBe(review.valueText?.(field, value, display, unit));
    }
  });

  it('카드 한 줄 요약이 같다', () => repeat((pick) => {
    const link: LinkView = {
      kind: pick.one(['applies', 'bare', 'unknown']), from: 'a', to: 'b', from_label: pick.one([undefined, '', '가']), to_label: pick.one([undefined, '나']),
    };
    const main: Change = {
      id: 1, op: pick.one(['create', 'update', 'link', 'other']), link: pick.one([null, link]),
      fields: pick.some(FIELDS, 3).map((field) => ({ field, label: pick.one([undefined, '적은 이름']), before: pick.one(VALUES), after: pick.one(VALUES) })),
    };
    const card: Card = { id: 1, key: 'k', name: '이름', title: pick.one([undefined, '', '제목']), type: pick.one(['door', 'none']), main };
    const display = pick.one(DISPLAYS);
    expect(summary(card, display)).toBe(review.summary?.(card, display));
  }));

  it('함께 볼 것의 글이 같다', () => repeat((pick) => {
    const items = pick.some(['가', '나', '다'], 3).map((name) => ({ name }));
    const touches = pick.one([null, undefined, { total: items.length + pick.number(3), items }]);
    const copies = pick.one([undefined, 0, 4]);
    expect(touchText(touches, copies)).toBe(review.touchText?.(touches, copies, DISPLAY));
  }));
});

describe('서버에 보낼 값', () => {
  it('승인할 때 보내는 것이 같다', () => repeat((pick) => {
    const change: Change = {
      id: 1, op: 'update', base_version: pick.one([undefined, null, 0, 3]), confirm: pick.one([undefined, null, { field: 'price', value: '45,000' }]),
    };
    const options = pick.one([undefined, {
      viewMs: pick.one([undefined, 0, 0.4, 0.6, 1200.7, -5]), confirmed: pick.one([undefined, false, true]),
      edits: pick.one([undefined, null, {}, { price: 50000 }, { price: null }, { name: '새 이름' }]),
    }]);
    expect(applyBody(change, options)).toStrictEqual(review.applyBody?.(change, options));
  }));

  it('달라진 칸만 모은 것이 같다', () => repeat((pick) => {
    const some = (): Record<string, FieldValue> => Object.fromEntries(pick.some(FIELDS, 4).map((field) => [field, pick.one(VALUES)]));
    const now = pick.one([null, undefined, some()]), then = pick.one([null, undefined, some()]);
    expect(changedAfter(now, then)).toStrictEqual(review.changedAfter?.(now, then));
  }));
});

describe('꼬리표와 까닭', () => {
  it('꼬리표가 같다', () => repeat((pick) => {
    const item: Item = {
      key: 'k', name: '이름', type: 'door', status: pick.one([undefined, '', 'active', 'draft', 'odd']),
      confidence: pick.one([undefined, '', 'confirmed', 'guess', 'odd']), stale: pick.one([undefined, false, true]), needs_check: pick.one([undefined, false, true]),
    };
    const display = pick.one(DISPLAYS);
    expect(badges(item, display)).toStrictEqual(view.badges?.(item, display));
  }));

  it('저장하지 못한 까닭이 같다', () => repeat((pick) => {
    const reasons = [
      '값이 비었습니다', '꼭 있어야 합니다', '모르는 door 입니다', 'attrs.size 칸이 꼭 있어야 합니다', '항목 — 꼴이 다릅니다 (D105)', 'left 는 고를 수 없음', '100 보다 커야 한다',
      '없다', '아니다', '않는다', '이름은 비울 수 없다', 'constructor 는 모르는 이름이다', '날짜 꼴이 아니다', '글이 길다 (D12·3)'];
    const paths = ['', 'text: ', 'name: ', 'attrs.size: ', 'payload.key: ', 'side: ', 'reason: ', 'constructor: ', ': '];
    const problems = pick.one([null, undefined, pick.some(paths, 3).map((path) => path + pick.one(reasons)), ['']]);
    const error = pick.one([null, '', '저장하지 못했습니다']);
    const display = pick.one([...DISPLAYS, null]);
    expect(problemLine(error, problems, display)).toBe(view.problemLine?.(error, problems, display));
  }));
});

describe('유형 지도', () => {
  it('점과 선이 같다', () => repeat((pick) => {
    const names = ['door', 'rule', 'c', 'd', 'e'];
    const cut = pick.number(5);
    const type = (name: string): { type: string; count?: number; external?: boolean } =>
      ({ type: name, count: pick.one([undefined, 0, 3]), external: pick.one([undefined, true]) });
    const map: TypeMap = {
      groups: pick.one([undefined, [{ key: 'one', label: '하나', types: names.slice(0, cut).map(type) }, { key: 'two', label: '둘', types: names.slice(cut).map(type) }, { key: 'none', label: '빈 것' }]]),
      links: pick.one([undefined, pick.some(['applies', 'bare', 'x'], 3).map((kind) => ({
        kind, pairs: pick.one([undefined, pick.some(names, 14).map((from): [string, string] => [from, pick.one(names)])]),
      }))]),
    };
    const display = pick.one(DISPLAYS), given = pick.one([map, map, map, null]);
    expect(mapElements(given, display)).toStrictEqual(view.mapElements?.(given, display));
  }));

  it('그림 모양이 같다', () => {
    for (const font of ['', 'Pretendard']) expect(mapStyle(font)).toStrictEqual(view.mapStyle?.(font));
  });
});
