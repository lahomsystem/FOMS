/** 생산 화면의 영어 보기에 맞춘 표시와, 한 때를 적는 글. 출고 화면에는 영어 표가 없어 늘 한글이다. */

interface ProductionWords {
  raw?: <E extends Element>(node: E) => E;
  on?: () => boolean;
}

const words = (): ProductionWords | undefined => (window as Window & { FomsProdLang?: ProductionWords }).FomsProdLang;

/** 항목 이름이나 직원 이름처럼 사람이 적은 글은 번역하지 않게 표시한다. */
export function raw<E extends Element>(n: E): E {
  const table = words();
  return table?.raw ? table.raw(n) : n;
}

export function isEnglish(): boolean {
  return !!words()?.on?.();
}

/** 서버가 준 때를 서울 시각으로 적는다. 비었거나 읽을 수 없으면 빈 글이다. 영어 보기에서는 오전 · 오후 대신 24시로 적는다. */
export function whenText(iso: string | null | undefined): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '';
  return d.toLocaleDateString('ko-KR', { timeZone: 'Asia/Seoul' }) + ' ' +
    d.toLocaleTimeString('ko-KR', { timeZone: 'Asia/Seoul', hour: '2-digit', minute: '2-digit', hourCycle: isEnglish() ? 'h23' : undefined });
}
