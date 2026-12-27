/** 자재 입력 창 시험에 쓰는 지어낸 자재와 도면. */

export const DAY = '2026-12-28';

const material = (id: number, name: string, category: string, unit: string, models: string[] | null, pinned = false, active = true) =>
  ({ id, name, category, unit, models, pinned, active });

export const materials = () => [
  material(1, 'MDF 18T', 'BOARD', '장', ['M-1', 'M-2', 'M-3'], true),
  material(2, 'PB 15T', 'BOARD', '장', null, true),
  material(3, '기타', 'ETC', '개', [], true),
  material(4, '흰 엣지', 'EDGE', 'm', ['E-1', 'E-2']),
  material(5, '<거울> & "유리"', 'GLASS', '장', []),
  material(6, '종류 모르는 풀', 'ODD', '통', []),
  material(7, '꺼 둔 경첩', 'HARDWARE', '개', ['H-1'], false, false),
  material(8, '꺼 둔 판재', 'BOARD', '장', [], true, false),
];

const line = (material_id: number | null, name: string, category: string, unit: string, model_no: string | null, qty: number) =>
  ({ material_id, name, category, unit, model_no, qty });

/** 1번은 여러 줄을 넣었고, 2번은 비었고, 3번은 자재가 없다고 표시했다. */
export const sheets = () => [
  {
    no: 1, ident: 'a/1', key: 'k 1', state: 'DONE', factory: 1, label: '거실 <장>', filename: 'one.png', changed: true,
    lines: [
      line(1, 'MDF 18T', 'BOARD', '장', 'M-1', 2.5),
      line(1, 'MDF 18T', 'BOARD', '장', 'M-99', 1.2),
      line(3, '기타', 'ETC', '개', null, 1),
      line(4, '흰 엣지', 'EDGE', 'm', null, 3),
      line(77, '없어진 판재', 'BOARD', '장', 'X-1', 1),
      line(null, '무늬목 & 시트', 'ETC', '롤', null, 1),
      line(null, 'LED 바', 'ETC', '개', ' L-1 ', 2),
    ],
  },
  { no: 2, ident: 'b2', key: 'k2', state: 'EMPTY', factory: 2, label: null, filename: 'two.png', changed: false, lines: null },
  { no: '3', ident: 'c3', key: 'k3', state: 'NONE', factory: null, label: null, filename: null, changed: false, lines: [] },
];

export const order = () => ({
  done: 2, total: 3, summary: null as string | null, sheets: sheets(),
  days: { [DAY]: { done: 1, total: 2, summary: null as string | null, keys: ['k3', 'k2'] } },
});

/** 다 넣은 주문. 날짜 줄 몫에는 합계 글이 없다. */
export const doneOrder = () => ({
  done: 3, total: 3, summary: 'MDF 18T 3장', sheets: sheets(),
  days: { [DAY]: { done: 2, total: 2, summary: null as string | null, keys: ['k3', 'k2'] } },
});
