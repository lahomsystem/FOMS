/** 글자마다 모양이 다른 글을 다루는 함수가 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import { exact, mixer } from './mixed-values';
import { openWizard, runOld } from './old-wizard';

type Fn = (...args: unknown[]) => unknown;

const mix = mixer(5);
const run = (): unknown => mix.pick([
  mix.build({ t: ['가', '나\n', '\n', '', '다 라', 3], c: ['#ff0000', '#000000', 'red', undefined], b: [true, false, 1, undefined] }),
  { t: '폭', c: '#ff0000', b: true }, { t: '깊이', c: '#000000', b: false }, null,
]);
const RUNS: unknown[] = [undefined, null, 'x', [], Array.from({ length: 61 }, (_, i) => ({ t: '가', c: '#000000', b: i % 2 === 0 })), ...Array.from({ length: 800 }, () => mix.many(6, run))];

/** 브라우저의 글 칸에 남는 꼴들. */
const RED = 'style="color: rgb(255, 0, 12)"';
const HTML = [
  '', '가', '가<br>', '가<br>나', '<br>', '<br><br>', '가<br><br>', '<div>가</div><div>나</div>', '가<div>나</div>', '가<br><div>나</div>',
  '<div>가<br></div><div><br></div><div>나</div>', '<p>가</p><p>나</p>', '<div><div>가</div></div>', '<div></div><div>가</div>', '가<div></div><div>나</div>',
  `<span ${RED}>가</span>나`, `<span ${RED}>가<br>나</span><br>다`, '<b>가</b><strong>나</strong>', '<span style="font-weight: 600">가</span><span style="font-weight: 500">나</span>',
  '<span style="font-weight: bolder">가</span>', '<span style="color: rgba(1,2,3,.5)">가</span>', '<span style="color: red">가</span>', '가<!-- 말 -->나', '가\n나',
  `<div ${RED}>가</div><div style="font-weight: bold">나<br><span>다</span></div>`, '<span></span><div>가</div>', '<span>\n</span><div>가</div>',
];

function results(find: (name: string) => Fn): Record<string, string[]> {
  const onText = (name: string): string[] => RUNS.map((runs) => { const given = structuredClone(runs); return exact([find(name)(given), given]); });
  const real = RUNS.filter(Array.isArray).map((runs) => runs.filter((one) => one?.t !== undefined));
  const read = HTML.map((html) => { const box = document.createElement('div'); box.innerHTML = html; document.body.append(box); return find('extractRuns')(box); });
  return {
    sanitizeRuns: onText('sanitizeRuns'),
    syncTextFromRuns: RUNS.map((runs) => { const o = { text: '옛 글', color: '#123456', runs: structuredClone(runs), bold: true }; find('syncTextFromRuns')(o); return exact(o); }),
    runsToLines: real.map((runs) => exact(find('runsToLines')(runs))),
    extractRuns: read.map(exact),
    firstStyleRun: [...read, ...real].map((runs) => exact(find('firstStyleRun')(runs))),
    measureRunWidth: ['', '가나', 'abc', '폭 2400'].flatMap((text) => [14, 20].flatMap((size) => [true, false].map((bold) => exact(find('measureRunWidth')(text, size, bold))))),
  };
}

test('조각을 다듬고 나누고 읽는 값이 모두 옛것과 같다', async () => {
  const old = await runOld(await openWizard(), { start: false });
  const before = results((name) => old.get<Fn>(name));
  await openWizard();
  const made: Record<string, unknown> = { ...await import('../../../frontend/drawing_wizard/core/text-runs') };
  expect(results((name) => made[name] as Fn)).toEqual(before);
  expect(before.extractRuns).toContain('[{"t":"가","c":"#ff000c","b":false},{"t":"나","c":"#000000","b":false}]');
  expect(new Set(before.sanitizeRuns).size).toBeGreaterThan(300);
});
