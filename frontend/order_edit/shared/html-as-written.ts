/** 옛 화면과 빈칸까지 똑같이 그려야 하는 조각을 만든다. */
import { html, type Html } from '../../shell/html';

type Value = Parameters<typeof html>[1];

/** `html` 처럼 값은 글자로만 넣고, 줄바꿈과 앞 빈칸은 적은 그대로 둔다. `html` 이 값 속의 줄바꿈은 잇지 않으므로 값으로 넘긴다. */
export function htmlAsWritten(strings: TemplateStringsArray, ...values: Value[]): Html {
  const lines: string[] = [];
  const filled: Value[] = [];
  strings.forEach((source, i) => {
    source.split('\n').forEach((line, n) => {
      if (n > 0) filled.push('\n');
      lines.push(line);
    });
    if (i < values.length) filled.push(values[i]);
  });
  return html(Object.assign(lines, { raw: lines }), ...filled);
}
