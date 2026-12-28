/** 표에 적힌 것을 모두 맞춰 본다. */
import { thingsToSee } from './eyes.mjs';
import { judge } from './judge.mjs';
import { Meaning } from './meaning.mjs';
import { leftOut, pairUp, readNewFiles, readOldFiles } from './table.mjs';

/** 짝마다 판정을 붙인다. 새 파일에 없는 것은 뺀다. */
export function judgeAll(matched, newFiles) {
  const found = matched.filter((one) => one.now);
  const meaning = new Meaning(newFiles, new Map(found.map(({ old, now }) => [now, old])));
  return found.map((one) => ({ ...one, ...judge(meaning, one.old, one.now) }));
}

/** 보고에 적을 것을 모두 모은다. `texts` 는 { old(경로), now(경로), pages } 로 파일의 글을 준다. */
export async function compareAll(entries, texts) {
  const files = { oldFiles: await readOldFiles(entries, texts.old, texts.pages), newFiles: await readNewFiles(entries, texts.now) };
  const matched = pairUp(entries, files);
  const pairs = judgeAll(matched, files.newFiles);
  const moved = new Set(matched.map((one) => one.old));
  const used = new Set(pairs.map((one) => one.now));
  return {
    pairs,
    gone: matched.filter((one) => !one.now),
    left: [...files.oldFiles.values()].flatMap((file) => leftOut(file, moved)),
    added: [...files.newFiles.values()].flatMap((file) => leftOut(file, used)).map(({ unit }) => unit),
    eyes: thingsToSee(files.oldFiles, files.newFiles, pairs),
    files,
  };
}
