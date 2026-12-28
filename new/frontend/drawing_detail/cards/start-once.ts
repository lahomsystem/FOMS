/**
 * 문서에서 한 번만 시작한다. 화면을 갈아 끼워도 문서에 건 듣기가 남아 새로 온 단추가 그대로 눌린다.
 *
 * 스위치를 바꾼 탭에는 옛 스크립트가 남아 있을 수 있다. 단추 하나에 두 스크립트가 붙지 않게 옛 스크립트와 같은 표시를 쓴다.
 */
export function startOnce(mark: string, start: () => void): void {
  const marks = window as unknown as Record<string, unknown>;
  if (marks[mark]) return;
  marks[mark] = true;
  start();
}

/** 그 표시를 쓰는 스크립트가 이 문서에서 시작했는지 본다. */
export function hasStarted(mark: string): boolean {
  return Boolean((window as unknown as Record<string, unknown>)[mark]);
}
