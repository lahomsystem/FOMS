/** 지금 쪽의 양옆으로 보일 쪽 수. */
const NEARBY = 2;

/** 쪽 단추를 낼 쪽 번호. 처음 · 끝 · 지금 쪽 둘레만 고르고, 건너뛴 자리에는 null 을 둔다. */
export function pagesToShow(current: number, total: number): (number | null)[] {
  const shown: (number | null)[] = [];
  let last = 0;
  for (let page = 1; page <= total; page += 1) {
    if (page !== 1 && page !== total && Math.abs(page - current) > NEARBY) continue;
    if (page - last > 1) shown.push(null);
    shown.push(page);
    last = page;
  }
  return shown;
}
