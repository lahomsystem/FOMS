/** 갈 날이 있는 실측 · AS 줄. 두 종류는 따로 묶는다. */
import type { Html } from '../../shell/html';
import type { MyTasks, ScheduleKind, ScheduleRow, UndatedRow } from './types';

/** 줄을 그리는 두 가지. 날이 잡힌 것과 방문일 미정. */
interface Draw {
  dated: (row: ScheduleRow, today: string) => Html;
  undated: (row: UndatedRow) => Html;
}

/** `kind` 한 종류의 줄. 날짜 순이고, 방문일 미정은 끝에 온다. */
export function visitRows(kind: ScheduleKind, { today, schedule, undated }: MyTasks, draw: Draw): Html[] {
  return [
    ...schedule.filter((row) => row.kind === kind).map((row) => draw.dated(row, today)),
    ...undated.filter((row) => row.kind === kind).map(draw.undated),
  ];
}
