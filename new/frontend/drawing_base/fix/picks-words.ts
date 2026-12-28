/** 바꿀 도면 고르기에 적는 안내 글. */

/**
 * 도면 단추를 그대로 누를 수 없는 까닭.
 * own 은 함께 보내는 마법사 도면이 바꿀 같은 자리(누르면 그 마법사 도면을 뺀다), sheet 는 마법사 도면이 바꾸거나 빼는 도면,
 * file 은 다른 파일이 고른 도면이다.
 */
export type Why = 'own' | 'sheet' | 'file';

/** 도면 key 마다 누를 수 없는 까닭. */
export type Taken = Map<string, Why>;

/** 숫자 끝소리에 맞춰 '은' · '는' 을 붙인다. */
function topic(numbers: number[]): string {
  const last = String(numbers[numbers.length - 1]).slice(-1);
  return `도면 ${numbers.join(', ')}${'013678'.includes(last) ? '은' : '는'}`;
}

/** 꺼진 단추의 까닭 한 줄. 없으면 빈 글이다. `keys` 는 지금 도면의 key 를 차례대로 담은 것이다. */
export function whyOff(taken: Taken, keys: string[]): string {
  const numbersOf = (why: Why): number[] => keys.flatMap((key, index) => (taken.get(key) === why ? [index + 1] : []));
  const own = numbersOf('own');
  const sheet = numbersOf('sheet');
  const file = numbersOf('file');
  return [
    own.length ? `${topic(own)} 전달 대기 마법사 도면이 바꿀 자리예요. 누르면 그 마법사 도면은 이번에 빼고 이 파일로 바꿔요.` : '',
    sheet.length ? `${topic(sheet)} 함께 보내는 마법사 도면으로 바뀌어서 고를 수 없어요.` : '',
    file.length ? `${topic(file)} 다른 파일이 이미 골랐어요.` : '',
  ].filter(Boolean).join(' ');
}

/** 전체 교체에서 쓰는 까닭 글. 다른 파일이 고른 도면은 어느 파일이 이어받는지 적는다. */
export function whyOffReplacingAll(taken: Taken, keys: string[], takerOf: (key: string) => string): string {
  const others = whyOff(new Map([...taken].filter(([, why]) => why !== 'file')), keys);
  const heirs = keys.flatMap((key, index) => (taken.get(key) === 'file' ? [`${topic([index + 1])} ${takerOf(key)} 파일이 이어받아요.`] : []));
  return (others ? `${others} ` : '') + heirs.join(' ');
}

export function headReplacingAll(currentCount: number, fileCount: number): string {
  return `전체 교체라 보내면 지금 도면 ${currentCount}장은 모두 빠지고 이번에 올린 ${fileCount}장만 남아요. `
    + '올린 파일마다 어느 옛 도면을 이어받는지 골라 주세요. 그래야 생산 진행 기록이 이어져요. 이어받을 도면이 없으면 \'새 도면\'을 골라요.';
}
