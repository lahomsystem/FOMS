/** 저장된 글과 줄을 서로 바꾼다. 주문에는 항목마다 '이름 : 금액' 한 줄씩 들어 있다. */
import { coerce, won } from './money';

export interface Line {
  label: string;
  amount: number;
}

function readLine(text: string): Line {
  const parts = /^(.+?)[:：]\s*(.+)$/.exec(text);
  if (parts) return { label: (parts[1] ?? '').trim(), amount: coerce(parts[2] ?? '') };
  return /^[0-9,\s]+원?$/.test(text) ? { label: '', amount: coerce(text) } : { label: text, amount: 0 };
}

/** 첫 줄은 주문서의 자유 입력 칸이 읽으므로 둘째 줄부터 돌려준다. */
export function linesAfterFirst(stored: string): Line[] {
  return stored.split(/\r\n|\r|\n/).map((text) => text.trim()).filter(Boolean).slice(1).map(readLine);
}

/** 이름에 쌍점이 있으면 서버가 그 뒤를 모두 금액으로 읽으므로 빈칸으로 바꾼다. 이름도 금액도 없는 줄은 뺀다. */
export function storedText(lines: Line[]): string {
  return lines
    .map(({ label, amount }) => ({ label: label.replace(/[\s:：]+/g, ' ').trim(), amount }))
    .filter(({ label, amount }) => label || amount > 0)
    .map(({ label, amount }) => {
      if (!label) return won(amount);
      return amount > 0 ? `${label} : ${amount.toLocaleString('ko-KR')}` : label;
    })
    .join('\n');
}
