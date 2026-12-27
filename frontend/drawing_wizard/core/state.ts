// @ts-nocheck — 옮긴 그대로다. 타입을 달고 나누면서 이 줄을 뗀다.
/** 마법사의 여러 파일이 함께 읽고 고치는 상태. */

export const wiz = {
  state: { v: 1, sheets: [] },
  current: 0,
  dirty: false,
  userDirty: false, // 사용자 조작으로 생긴 변경만 true(자동 저장 대상 판정)
  autosaveSuspended: false, // 충돌을 '내 버전 유지'로 넘긴 뒤 자동 저장 금지(사람이 저장 버튼을 눌러야 덮어쓴다)
  baseUpdatedAt: null,
  selected: null, // 주 선택(primary) 주석 객체 id — 단일 선택 경로 호환용(selectedIds 의 마지막)
  selectedIds: [], // 다중 선택 id 배열(SSOT). 단일=길이1, 없음=길이0, 그룹=길이≥2
  dragActive: false, // 노드 드래그/변형·경계선 드래그 진행 중(자동 저장 억제)
};
