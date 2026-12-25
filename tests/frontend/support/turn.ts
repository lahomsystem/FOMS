/** Node 의 `setImmediate`. 이 저장소의 타입 검사는 Node 타입을 불러오지 않아 쓰는 만큼만 적는다. */
declare function setImmediate(done: () => void): unknown;

/**
 * 밀려 있던 일이 한 차례 돌 때까지 기다린다.
 * 윈도우에서 `setTimeout(…, 0)` 은 15ms 까지 쉬므로, 여러 번 기다리는 시험은 이것을 쓴다.
 * 시계로 미룬 일(`setTimeout`)은 기다리지 않는다. 그런 일은 가짜 시계를 돌려서 본다.
 */
export function nextTurn(): Promise<void> {
  return new Promise((resolve) => { setImmediate(resolve); });
}
