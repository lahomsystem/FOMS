/** 이 운임을 고치거나 되돌려도 함께 시공한 분의 운임은 그대로일 때, 창에 알릴 글. */

import type { CoWorker } from './types';

interface Mates {
  worker: string;
  mates: readonly CoWorker[];
  /** 그날 간 집이 달라 운임을 따로 계산하는 분들. */
  apart: readonly string[];
  /** 이미 고친 운임이라 [자동으로 되돌리기]가 보인다. */
  fixed: boolean;
}

export function namesOf(workers: readonly CoWorker[]): string {
  return workers.map(({ worker }) => worker).join(', ');
}

export function lockedNames(workers: readonly CoWorker[]): string {
  return namesOf(workers.filter(({ locked }) => locked));
}

/** 운임을 되돌려도 고친 그대로 남는 분을 알리는 글. 없으면 빈 글이다. */
export function keptFreight(mates: readonly CoWorker[] = []): string {
  const kept = namesOf(mates.filter((mate) => mate.override_entry_id));
  return kept && `${kept} 님 운임은 고친 그대로 남으니, 필요하면 따로 되돌려 주세요.`;
}

export function mateNotes({ worker, mates, apart, fixed }: Mates): string[] {
  const locked = lockedNames(mates);
  const others = apart.join(', ');
  const kept = fixed ? keptFreight(mates) : '';
  return [
    locked && `${locked} 님 줄은 두 분이 체크해 잠겨 있습니다. 같이 고치려면 ${locked} 님 줄의 [확인 풀기]를 먼저 눌러 주세요.`,
    others && `같이 시공한 ${others} 님은 그날 간 집이 달라 운임을 따로 계산합니다. 여기서 고쳐도 ${others} 님 운임은 바뀌지 않습니다.`,
    kept && `[자동으로 되돌리기]는 ${worker} 님 운임만 되돌립니다. ${kept}`,
  ].filter(Boolean);
}
