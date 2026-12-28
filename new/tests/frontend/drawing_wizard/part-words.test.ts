/** 그림 종류를 알리는 글과 주방 짝 규칙이 옛 스크립트와 같은 답을 내는지 본다. */

import { describe, expect, test } from 'vitest';
import type { PairItem } from '../../../frontend/drawing_wizard/part/pair';
import { anyPart, dice, LABELS, picture, sameParts } from './part-kit';

const ROUNDS = 600;
const many = <T>(seed: number, make: (roll: ReturnType<typeof dice>) => T): T[] => {
  const roll = dice(seed);
  return Array.from({ length: ROUNDS }, () => make(roll));
};

describe('종류를 알리는 글', () => {
  test('딱지 글과 미니 막대 글', async () => {
    const seen = await sameParts(({ text }) => many(1, (roll) => {
      const part = anyPart(roll), at = roll.pick([0, 0.5, 0.7]);
      return [text.badgeInfo(part, at, roll.next() < 0.5), text.partHint(part, at)];
    }));
    expect(new Set(seen.map(([badge]) => (badge as { kind: string }).kind))).toEqual(new Set(['ai', 'user', 'unsure', 'wait']));
  });

  test('이름이 없거나 확신이 숫자가 아닌 그림', async () => {
    await sameParts(({ text }) => [null, undefined, { label: '사진', src: 'ai', conf: NaN }, { label: '미분류', src: 'ai' }].map((part) => {
      const one = part as Parameters<typeof text.partHint>[0];
      return [text.badgeInfo(one, 0.5, false), text.badgeInfo(one, 0.5, true), text.partHint(one, 0.5)];
    }));
  });

  test('받침에 맞춘 말', async () => {
    const [door, inside, photo] = await sameParts(({ text }) => ['정면·도어', '정면·내부', '사진', '서울', '', 'ABC', '그림 아님'].map(text.withRo));
    expect([door, inside, photo]).toEqual(['정면·도어로', '정면·내부로', '사진으로']);
  });

  test('여러 장을 한꺼번에 바꿀 때는 사람이 이미 같은 이름으로 정한 그림을 뺀다', async () => {
    const plans = await sameParts(({ text }) => many(2, (roll) => {
      const objects = Array.from({ length: roll.upTo(5) }, (_, n) => picture(`p${n}`, { part: anyPart(roll) }));
      const note = { id: 't', type: 'text', x: 0, y: 0, w: 1, rotation: 0, text: '', size: 1, color: '', bold: false, align: 'left' } as const;
      return text.multiLabelPlan([...objects, note], roll.pick(LABELS));
    }));
    expect(plans.some((plan) => plan.change.length < plan.count)).toBe(true);
  });
});

describe('주방 짝 규칙', () => {
  const items = (roll: ReturnType<typeof dice>): PairItem[] => Array.from({ length: roll.upTo(5) }, (_, n) => ({
    id: `p${n}`, label: roll.pick(LABELS), ai: roll.pick(LABELS.slice(0, 5)), conf: roll.next(), hatch: roll.pick([null, 0, 0.05, 0.1, 0.12, 0.4]),
  }));

  test('짝을 지은 이름과 짝이 풀렸다는 안내', async () => {
    const seen = await sameParts(({ pair }) => many(3, (roll) => {
      const before = items(roll), next = pair.pairLabels(before, 0.5);
      return { next, note: pair.releaseNote(before, next, 0.5) };
    }));
    const notes = new Set(seen.map(({ note }) => note));
    expect(notes.has('')).toBe(true);
    expect(notes.size).toBeGreaterThan(3);
  });

  test('짝 규칙이 정한 이름인지와 주방 제품인지', async () => {
    await sameParts(({ pair }) => [
      many(4, (roll) => pair.pairChanged(anyPart(roll), 0.5)),
      ['주방 하부장', '주방 냉장고장', '붙박이장', '', null, '홈바', '아일랜드'].map(pair.isKitchen),
    ]);
  });
});

describe('칩에 적는 글', () => {
  test('진행 글과 장수', async () => {
    await sameParts(({ status }) => [true, false, null].flatMap((loading) => [0, 1, 3, 4].flatMap((done) => [0, 3].flatMap((total) => [
      status.progressParts(done, total, loading, false), status.progressParts(done, total, loading, true),
      status.progressText(done, total, loading), status.unsureText(done)]))));
  });

  test('다음 미분류 그림과 화면을 옮길 거리', async () => {
    const picked = await sameParts(({ status }) => many(5, (roll) => {
      const list = Array.from({ length: roll.upTo(6) }, (_, n) => (
        { id: `p${n}`, x: roll.upTo(900), y: roll.upTo(400), unsure: roll.next() < 0.4 }));
      const low = roll.upTo(500);
      return [status.nextUnsorted(list, roll.pick([null, 'p0', 'p2', 'p4'])),
        status.scrollShift(low, low + roll.upTo(500), roll.upTo(300), 300 + roll.upTo(400))];
    }));
    expect(picked.some(([id]) => id === null) && picked.some(([id]) => id === 'p1')).toBe(true);
  });
});
