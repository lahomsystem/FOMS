/** 인감 그림을 불러오지 못하면 깨진 그림 대신 감춘다. */

function hideBrokenStamp(event: Event): void {
  const image = event.target;
  if (image instanceof HTMLImageElement && image.classList.contains('erp-est-stamp')) image.classList.add('erp-est-hidden');
}

/**
 * 그림을 못 불러온 신호는 위로 올라오지 않으므로 내려가는 길에 받는다.
 * 그림으로 뜰 때 body 에 붙이는 복제본의 인감도 감춰야 해서 문서에 묶는다.
 * 문서는 화면을 갈아 끼워도 남으니 묶음이 처음 돌 때 한 번만 부른다.
 */
export function startEstimateStamp(): void {
  document.addEventListener('error', hideBrokenStamp, true); // perf-ok: main.ts 가 처음 돌 때 한 번만 부른다
}
