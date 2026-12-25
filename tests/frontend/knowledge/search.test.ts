/** 찾기 · 지식 목록의 계산 — 옛 node 시험이 넣던 값과 나와야 하던 값 그대로. */
import { describe, expect, it } from 'vitest';
import type { Display } from '../../../frontend/knowledge/lib/types';
import {
  GRADE_TONES, STATUS_TONES, erpChip, keyFields, linkSummary, num, pageQuery, pagerText, pickStartType, previewPos,
  rowModel, shortDay, stepIndex, toneCls, usageBars,
} from '../../../frontend/knowledge/search/view';

const DISPLAY: Display = {
  types: { build_rule: { label: '제작 조건', color: '#0f766e', icon: 'fa-screwdriver-wrench' } },
  links: { evidence_of: { label: '근거', color: '#be185d', out: '근거로 받친 항목', in: '근거 관찰' },
           applies_to: { label: '적용', color: '#2563eb', out: '적용 대상', in: '적용되는 규칙' } },
  layers: { common: '공통 바탕' }, brands: { COMMON: '공통' },
  statuses: { draft: '초안', active: '사용 중', retired: '사용 중지' },
  confidences: { confirmed: '확정', evidenced: '근거 있음', observed: '관찰' },
  grades: { A: '낮음', B_LIGHT: '보통', B: '높음' },
};
const item = (extra: Record<string, unknown> = {}) => ({
  key: 'common/fit', name: '합성 규칙', type: 'build_rule', layer: 'common', brand: 'COMMON', status: 'active',
  confidence: 'confirmed', grade: 'A', usage_count: 1204, checked_at: '2026-10-28', stale_after: '2027-01-26',
  stale: false, needs_check: false, ...extra,
});
const WARN = 'f-tag-minimal f-tag-warning';

describe('표 줄 모양', () => {
  it('이름표 · 색 · 꼬리표가 정한 대로 나온다', () => {
    const icons = { build_rule: 'build' };
    const a = rowModel(item(), DISPLAY, icons);
    const b = rowModel(item({ status: 'draft', confidence: 'observed', grade: 'B_LIGHT', needs_check: true, stale: true,
                              stale_after: '2026-11-12', checked_at: null, usage_count: 0 }), DISPLAY, icons);
    const c = rowModel(item({ status: 'retired', type: 'nope', confidence: 'evidenced', grade: null, stale_after: null }),
                       DISPLAY, icons);
    expect([a.name, a.typeLabel, a.icon, a.team, a.brand, a.status])
      .toEqual(['합성 규칙', '제작 조건', 'build', '공통 바탕', '공통', '사용 중']);
    expect([a.statusCls, a.conf, a.confIcon, a.confCls, a.grade, a.gradeCls, a.used])
      .toEqual(['f-tag-success', '확정', 'endorsed', 'f-i-primary', '낮음', 'f-tag-minimal f-tag-success', '1,204']);
    expect(a.due).toEqual({ text: '2027-01-26', warn: false });
    expect(a.flags).toEqual([]);
    expect([b.status, b.statusCls, b.confIcon, b.confCls, b.grade, b.gradeCls])
      .toEqual(['초안', 'f-tag-minimal f-tag-primary', 'eye-open', 'f-i-warning', '보통', 'f-tag-minimal f-tag-warning']);
    expect(b.due).toEqual({ text: '11-12 지남', warn: true });
    expect([b.checked, b.used]).toEqual(['—', '0']);
    expect(b.flags).toEqual([{ text: '확인 필요', cls: WARN }]);
    expect([c.status, c.statusCls, c.typeLabel, c.icon, c.grade, c.gradeCls, c.due.text])
      .toEqual(['사용 중지', 'f-tag-minimal f-tag-danger', 'nope', 'circle', '—', '', '—']);
  });

  it('수정 대기와 엇갈림을 따로 붙이고 수를 모르면 확인 필요 하나만 붙인다', () => {
    const flags = (extra: Record<string, unknown>) => rowModel(item(extra), DISPLAY, {}).flags;
    expect(flags({ needs_check: true, open_changes: 2, conflicts: 1 }))
      .toEqual([{ text: '수정 대기 2', cls: WARN }, { text: '엇갈림 1', cls: WARN }]);
    expect(flags({ needs_check: true, open_changes: 0, conflicts: 1 })).toEqual([{ text: '엇갈림 1', cls: WARN }]);
    expect(flags({ needs_check: true })).toEqual([{ text: '확인 필요', cls: WARN }]);
    expect(flags({ needs_check: false, open_changes: 0, conflicts: 0 })).toEqual([]);
  });

  it('상태와 위험 등급 꼬리표에는 무채색이 없다', () => {
    for (const table of [STATUS_TONES, GRADE_TONES]) {
      for (const cls of Object.values(table)) expect(cls).toMatch(/f-tag-(primary|success|warning|danger)\b/);
      expect(new Set(Object.values(table)).size).toBe(3);
    }
    expect(GRADE_TONES).toEqual({ A: 'f-tag-minimal f-tag-success', B_LIGHT: 'f-tag-minimal f-tag-warning', B: 'f-tag-danger' });
  });
});

describe('수 글과 자리', () => {
  it('처음 유형 · 수 · 미리 보기 자리 · 앞뒤 줄', () => {
    const order = ['brand', 'product_line', 'build_rule'];
    const counts = { brand: 0, product_line: 3 };
    expect([pickStartType('build_rule', counts, order), pickStartType('', counts, order),
            pickStartType('ext_calculator', counts, order), pickStartType('', {}, order), pickStartType('', {}, []),
            num(0), num(999), num(1204), num(1234567), num('x'),
            previewPos(3, 10), previewPos(-1, 10), previewPos(0, 0),
            stepIndex(0, -1, 4), stepIndex(-1, 1, 4), stepIndex(3, 1, 4), stepIndex(1, 1, 4)])
      .toEqual(['build_rule', 'product_line', 'product_line', 'brand', '', '0', '999', '1,204', '1,234,567', '0',
                '10개 중 4번째', '', '', -1, 0, -1, 2]);
  });

  it('쓰인 곳 막대 · 색 갈래 · ERP 칩', () => {
    expect(usageBars({ cs_draft: 37, erp_action: 4, chatbot: 12 })).toEqual([
      { key: 'cs_draft', label: '상담 초안', n: 37, pct: 100 },
      { key: 'erp_action', label: '업무 제안', n: 4, pct: 11 },
      { key: 'chatbot', label: '물어보기 답변', n: 12, pct: 32 }]);
    expect(usageBars({}).map((b) => b.pct)).toEqual([0, 0, 0]);
    expect(usageBars(null).map((b) => b.n)).toEqual([0, 0, 0]);
    expect([toneCls('success'), toneCls('nope'), shortDay('2026-11-13'), shortDay('어제')])
      .toEqual(['f-tag-minimal f-tag-success', 'f-tag-minimal f-tag-primary', '11-13', '어제']);
    expect(erpChip({ rel: 'applies_to', type_label: '주문 품목', label: '합성 붙박이장', note: '이름으로 이어져요' }))
      .toEqual({ icon: 'cube', text: '주문 품목 · 합성 붙박이장', note: '이름으로 이어져요' });
    expect(erpChip({ rel: 'at_step', type_label: '주문', label: '합성 재단', note: 'ERP 단계 · 생산' }))
      .toEqual({ icon: 'timeline-bar-chart', text: '주문 · 합성 재단', note: 'ERP 단계 · 생산' });
  });

  it('연결 수 · 속성 칸 · 쪽 글 · 주소 물음 글', () => {
    const groups = [{ kind: 'applies_to', direction: 'out', count: 2 }, { kind: 'evidence_of', direction: 'in', count: 3 },
                    { kind: 'nope', direction: 'out', count: 1 }];
    const fields = [['payload.pref_label', '한글 이름'], ['payload.min_depth', '깊이'], ['checked_at', '확인'],
                    ['payload.unit', '단위'], ['payload.a', '가'], ['payload.b', '나']]
      .map(([path, label]) => ({ path: path!, label: label! }));
    expect(linkSummary(groups, DISPLAY)).toEqual({ rows: [{ kind: 'applies_to', label: '적용 대상', n: 2 },
      { kind: 'evidence_of', label: '근거 관찰', n: 3 }, { kind: 'nope', label: 'nope', n: 1 }], total: 6 });
    expect(linkSummary(null, DISPLAY)).toEqual({ rows: [], total: 0 });
    expect(keyFields(fields).map((f) => f.label)).toEqual(['깊이', '단위', '가']);
    expect(keyFields(fields, 1).map((f) => f.label)).toEqual(['깊이']);
    expect([pagerText(1, 25, 1204, '사용 횟수 많은 순'), pagerText(3, 25, 60, ''), pagerText(1, 25, 0, 'x')])
      .toEqual(['1,204개 중 1–25 (사용 횟수 많은 순)', '60개 중 51–60', '0개']);
    expect([pageQuery('search', ' 문짝 '), pageQuery('search', ''), pageQuery('table', 'build_rule'), pageQuery('table', '')])
      .toEqual(['?tab=search&q=%EB%AC%B8%EC%A7%9D', '?tab=search', '?tab=table&type=build_rule', '?tab=search']);
  });
});
