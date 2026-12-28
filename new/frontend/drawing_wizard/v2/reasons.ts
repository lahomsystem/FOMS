/** '컴퓨터가 본 것' 목록에서 그림마다 왜 그 종류로 보았는지 적는 글. */
import type { ImageObject, Part } from '../core/types';
import { simOf } from '../part/memory';
import type { V2Core } from './core-types';
import { percent } from './parts';
import type { Plan } from './types';

/** 사람이 고른 비슷한 그림을 따른 이름표. 얼마나 닮았는지는 이 창에서 따른 그림만 안다. */
function memText(id: string): string {
  const sim = simOf(id);
  return '사람이 고른 비슷한 그림을 따름' + (typeof sim === 'number' ? ' · 닮음 ' + percent(sim) : '');
}

/** AI 가 짐작한 것과 이름표가 다르거나 확신이 낮은 까닭. 덧붙일 것이 없으면 빈 글자다. */
function guessNote(o: ImageObject, plan: Plan): string {
  const { part } = o, guess = plan.g.guess[o.id];
  if (guess) { return '칸 확신 ' + percent(guess.conf) + ' · 종류 확인'; }
  if (!part || part.src === 'user') { return ''; }
  if (plan.g.labels[o.id] === '미분류' && typeof part.conf === 'number') { return '확신이 낮아 미분류'; }
  if (/\.m$/.test(String(part.head || ''))) { return memText(o.id); }
  return isRepaired(part) ? '짝 규칙으로 고침' : '';
}

/** 짝을 맞추는 규칙이 AI 의 이름표를 바꿨는지. */
function isRepaired({ ai, label }: Part): boolean { return !!ai && !!label && label !== '미분류' && ai !== label; }

function pairNote(core: V2Core, o: ImageObject, partner: ImageObject | undefined): string {
  if (!partner) { return ''; }
  const h1 = core.hatch(o), h2 = core.hatch(partner);
  if (typeof h1 !== 'number' || typeof h2 !== 'number' || Math.abs(h1 - h2) < 0.05) { return '크기가 같은 짝'; }
  return h1 > h2 ? '빗금이 짝보다 많음' : '빗금이 짝보다 적음';
}

/** 그 종류로 본 까닭. */
export function reasonOf(core: V2Core, o: ImageObject, plan: Plan, partner: ImageObject | undefined): string {
  const conf = o.part?.conf, known = typeof conf === 'number' ? 'AI 확신 ' + percent(conf) : '종류를 아직 몰라요';
  return [o.part?.src === 'user' ? '사람이 고름' : known, guessNote(o, plan), pairNote(core, o, partner)].filter(Boolean).join(' · ');
}
