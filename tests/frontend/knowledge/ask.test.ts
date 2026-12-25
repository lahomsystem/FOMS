/** 물어보기 화면의 순수 계산 — 답 → 화면 값, 피드백 본문, 설정 바뀐 칸, 질문 목록, 옆 창 값. 합성 값만. */
import { describe, expect, it } from 'vitest';
import {
  answerView, feedbackBody, feedbackUrl, gapRows, leftText, settingsChanges, stateText,
} from '../../../frontend/knowledge/ask/answer-view';
import type { Answer, SettingField } from '../../../frontend/knowledge/ask/types';
import {
  askedLine, certaintyTag, dayLabel, erpChips, gapCounts, historyLists, kindTag, readView, secsLabel,
} from '../../../frontend/knowledge/ask/view';

const DISPLAY = { types: {}, links: {}, confidences: { confirmed: '확정' }, layers: { common: '공통 바탕' } };

const ANSWER: Answer = {
  id: 7, answer: '합성 규격 650mm 입니다.', unknown: false, confidence: 'confirmed', certainty: 'high',
  evidence: [{ key: 'common/sliding', name: '슬라이딩 깊이', type: 'spec', confidence: 'confirmed', checked_at: '2026-10-30' }],
  checks: [{ key: 'common/old', name: '옛 몰딩 조건', why: '확인 날이 지남' }], card_links: true,
};

describe('답 → 화면 값', () => {
  it('근거 칩 · 링크 · 확신 줄', () => {
    const view = answerView(ANSWER, DISPLAY);
    expect([view.cls, view.badge, view.confidence]).toEqual(['is-answer', '', '근거: 확정 · 답이 맞을 가능성: 높음']);
    expect(view.chips).toEqual([{ key: 'common/sliding', name: '슬라이딩 깊이', type: 'spec',
      href: '/brain/items/common/sliding', meta: '확정 · 마지막 확인 2026-10-30' }]);
    expect(view.checks).toBe('확인 중이라 답에 쓰지 않은 지식: 옛 몰딩 조건(확인 날이 지남)');
    expect(view.fixLink).toBe('/brain/items/common/sliding#brain-card-propose');
    expect(view.feedback.map((f) => f.value)).toEqual(['helpful', 'not_helpful', 'wrong']);
    const closed = answerView({ ...ANSWER, card_links: false }, DISPLAY);
    expect([closed.chips[0]?.href, closed.fixLink]).toEqual([null, null]);
    const unknown = answerView({ id: 8, answer: '모름 글', unknown: true, evidence: [] }, DISPLAY);
    expect([unknown.cls, unknown.badge, unknown.confidence]).toEqual(['is-unknown', '모름', '']);
  });

  it('피드백 본문 · 주소 · 남은 수 · 상태 줄', () => {
    expect(feedbackBody('wrong', ' 650 이 아니라 600 ')).toEqual({ feedback: 'wrong', note: '650 이 아니라 600' });
    expect(feedbackBody('helpful', '무시')).toEqual({ feedback: 'helpful' });
    expect(feedbackBody('x')).toBeNull();
    expect(feedbackUrl('/api/brain/chat/questions/0/feedback', 42)).toBe('/api/brain/chat/questions/42/feedback');
    expect([leftText(3), leftText(-1)]).toEqual(['오늘 남은 질문 3번', '오늘 남은 질문 0번']);
    expect(stateText({ enabled: false, is_admin: true })).toContain('꺼져 있습니다');
    expect(stateText({ enabled: true, is_admin: true, cap_ready: false })).toContain('하루 비용 한도');
    expect(stateText({ enabled: true, can_ask: true })).toBe('');
  });

  it('설정은 바뀐 칸 가운데 맞는 값만 보낸다', () => {
    const fields: SettingField[] = [
      { name: 'enabled', kind: 'bool', value: false },
      { name: 'stage', kind: 'choice', value: 'admin', choices: [{ value: 'admin' }, { value: 'leads' }] },
      { name: 'per_person_daily', kind: 'int', value: 20 },
      { name: 'daily_cap_usd', kind: 'money', value: null },
      { name: 'max_tokens', kind: 'int', value: 800 },
      { name: 'model', kind: 'choice', value: 'sample-a', choices: [{ value: 'sample-a' }] },
    ];
    const raw = { enabled: true, stage: 'leads', per_person_daily: '20', daily_cap_usd: '2.50', max_tokens: 'abc', model: 'sample-a' };
    expect(settingsChanges(fields, raw)).toEqual({
      changes: { enabled: true, stage: 'leads', daily_cap_usd: '2.50' }, bad: ['max_tokens'] });
  });

  it('부족한 지식 줄', () => {
    const gaps = { layers: { common: [{ label: '사무 생활 질문', count: 2, wrong: 1, last: '2026-11-02' }], cs: [] } };
    expect(gapRows(gaps, DISPLAY)).toEqual([
      { layer: 'common', text: '공통 바탕 · 사무 생활 질문: 2건(틀린 답 1건), 마지막 2026-11-02' }]);
  });
});

describe('질문 목록과 옆 창 값', () => {
  it('갈래마다 아래 줄 · 아이콘 · 때', () => {
    const lists = historyLists({
      today: [{ id: 1, text: '몰딩 높이?', unknown: true, certainty_label: '', ask_label: '도면팀', asked_at: '2026-11-14T10:42' },
        { id: 2, text: '슬라이딩 깊이?', certainty_label: '높음', ask_label: '', asked_at: '2026-11-14T09:05' }],
      week: [{ id: 3, text: '출장비?', erp: true, certainty_label: '보통', asked_at: '2026-11-12T16:00' }],
    });
    expect(lists.today.map((r) => [r.sub, r.icon, r.when])).toEqual([
      ['모름 · 도면팀', 'help', '10:42'], ['회사 지식 · 높음', 'properties', '09:05']]);
    expect(lists.week).toEqual([{ id: 3, text: '출장비?', sub: '주문 조회 · 보통', icon: 'data-lineage', when: '11-12' }]);
    expect([lists.count, historyLists({ today: [], week: [] }).empty, historyLists(null).count]).toEqual([2, true, 0]);
  });

  it('주문을 읽지 않은 답은 옆 창 값이 없다', () => {
    expect([readView(null), readView({ order: null }), erpChips({ kind: 'knowledge', erp: null })]).toEqual([null, null, []]);
    expect(kindTag({ unknown: true })).toMatchObject({ text: '모름', tone: 'warning' });
    expect(kindTag({ kind: 'knowledge' })).toBeNull();
    expect(certaintyTag({ certainty: 'medium' })).toEqual({ text: '보통', tone: 'warning' });
    expect(certaintyTag({ unknown: true, certainty: 'high' })).toBeNull();
    expect([0, 40, 1349, null].map(secsLabel)).toEqual(['0.1초 미만', '0.1초 미만', '1.3초', '']);
    expect([dayLabel('2026-11-20'), dayLabel('모름')]).toEqual(['11-20 (금)', '모름']);
    expect(gapCounts({ layers: { cs: [{ label: 'a', count: 1, wrong: 2, last: '' }, { label: 'b', count: 1, wrong: 0, last: '' }],
      drawing: [{ label: 'c', count: 1, last: '' }] } })).toEqual({ gaps: 3, wrong: 2 });
    expect(gapCounts(null)).toEqual({ gaps: 0, wrong: 0 });
    expect(askedLine('합성', '10:00', 0)).toBe('합성 · 10:00');
  });
});
