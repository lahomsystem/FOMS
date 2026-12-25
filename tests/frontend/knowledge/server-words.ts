/** 서버가 주는 것과 같은 꼴의 준비물 — 저장을 거절한 까닭과 유형 지도. */
import type { Display } from '../../../frontend/knowledge/lib/types';
import type { TypeMap } from '../../../frontend/knowledge/ontology/map-elements';

export const PROBLEM_NAMES: Display = {
  fields: { name: '이름', text: '내용', valid_from: '유효 시작', valid_to: '유효 끝', checked_at: '마지막 확인', evidence_ref: '근거 위치' },
  choices: { 'payload.quote_kind': { hinge: '여닫이', slide: '슬라이딩', linear: 'cm 비례', none: '최소 없음', floor: '최소 길이 직접' },
    'payload.rule_kind': { requires: '필요', excludes: '함께 못 함', limit: '한도' } },
};

/** 서버 글 → 화면 글. */
export const PROBLEMS: [string, string][] = [
  ['valid_from: valid_to 보다 늦다', '유효 시작: 유효 끝보다 늦습니다'],
  ['key: 지식 코드 꼴이 맞지 않는다', '지식 코드 형식이 맞지 않습니다'],
  ['reason: 꼭 있어야 한다', '사유: 꼭 있어야 합니다'],
  ['text: 2000자 이하 글이어야 한다', '내용: 2000자 이하 글이어야 합니다'],
  ['text: 설명 칸이 꼭 있어야 한다', '설명 입력란은 꼭 채워야 합니다'],
  ['payload.quote_kind: 견적 규칙 종류 — hinge / slide / linear / none / floor 가운데 하나여야 한다',
    '견적 규칙 종류: 여닫이 / 슬라이딩 / cm 비례 / 최소 없음 / 최소 길이 직접 가운데 하나여야 합니다'],
  ['payload.decision_no: 결정 번호 — 꼴(D\\d{1,5})이 맞지 않는다', '결정 번호: 형식이 맞지 않습니다'],
  ['payload.low: 아래 끝이 위 끝보다 크다', '아래 끝이 위 끝보다 큽니다'],
  ['payload.band_high: 값 위 끝 — 0 ~ 100,000,000원 안이어야 한다', '값 위 끝: 0 ~ 100,000,000원 안이어야 합니다'],
  ['payload.occurred_at: 일어난 때 — 시각(YYYY-MM-DD HH:MM)이어야 한다', '일어난 때: 시각(YYYY-MM-DD HH:MM)이어야 합니다'],
  ['payload.value: 값이 아래 끝 ~ 위 끝 밖이다', '값이 아래 끝 ~ 위 끝 밖입니다'],
];

/** 옛 화면과 견주기만 하는 나머지 서버 글. */
export const MORE_PROBLEMS = [
  'after: 수정 내용 꼴이 맞지 않는다', 'base_version: 기준 버전 꼴이 맞지 않는다', 'checked_at: 마지막 확인 — 날짜(YYYY-MM-DD)여야 한다',
  'checked_at: 마지막 확인 칸이 꼭 있어야 한다', 'evidence_ref: 결정 근거(원장 번호) — 200자 이하 글이어야 한다',
  'name: 200자 이하 한 줄이어야 한다', 'payload.aliases: 비슷한 말 — 20개 이하 짧은 글 목록이어야 한다',
  'payload.door_kinds: 맞는 문 방식 — 정한 값 목록이어야 한다', "payload.from_price: '부터' 값 — 수여야 한다",
  'payload.lead_days: 제작 기간 — 정수여야 한다', 'payload.rule_kind: 조건 꼴 — requires / excludes / limit 가운데 하나여야 한다',
  'payload.unit: 값이 있으면 단위가 꼭 있어야 한다', 'payload.unit: 단위 — mm / cm / m / 개 / kg / % / 일 / 통 / 자 가운데 하나여야 한다',
  'valid_to: 판촉 정책은 유효 끝이 꼭 있어야 한다(D124)'];

const GROUPS: Record<string, string[]> = {
  common: ['brand', 'product_line', 'option', 'spec', 'build_rule', 'policy', 'price_rule', 'owner_decision', 'term', 'fact', 'process_step'],
  cs: ['situation', 'template', 'lesson', 'tone', 'image_read_rule'],
  drawing: ['part_kind', 'bom_rule', 'drawing_rule'],
  observation: ['case', 'image_read', 'photo_observation'],
  agent_work: ['conflict', 'question'],
  external: ['ext_calculator', 'ext_setting', 'ext_erp_stage'],
  external_copy: ['ext_macro', 'ext_store', 'ext_screen', 'ext_form'],
};
const inGroups = (...keys: string[]): string[] => keys.flatMap((key) => GROUPS[key]!);
const pairs = (starts: string[], ends: string[]): [string, string][] =>
  starts.flatMap((start) => ends.map((end): [string, string] => [start, end]));
const KNOWLEDGE = inGroups('common', 'cs', 'drawing');

export const MAP: TypeMap = {
  groups: Object.entries(GROUPS).map(([key, types]) => ({ key, label: key,
    types: types.map((type) => ({ type, count: 1, external: key.startsWith('external') })) })),
  links: [
    { kind: 'about', pairs: pairs(inGroups('agent_work'), KNOWLEDGE) },
    { kind: 'evidence_of', pairs: pairs(inGroups('observation'), KNOWLEDGE) },
    { kind: 'copy_in', pairs: pairs(inGroups('common'), [...inGroups('external_copy'), 'template']) },
    { kind: 'supersedes', pairs: pairs(['owner_decision'], KNOWLEDGE) },
    { kind: 'decided_by', pairs: pairs(KNOWLEDGE.filter((type) => type !== 'owner_decision'), ['owner_decision']) },
    // 시작마다 잇는 끝이 다르다
    { kind: 'value_from', pairs: [...pairs(['product_line', 'option', 'spec', 'price_rule'], ['ext_calculator', 'ext_setting']),
      ...pairs(['process_step'], inGroups('external')), ...pairs(['bom_rule'], ['ext_calculator'])] },
  ],
};
