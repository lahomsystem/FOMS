/** 지사 카드에 적은 것을 저장할 모양으로 모은다. */

import type { BranchSetting, MeasureSetting } from '../../branch/types';
import type { Origin } from '../../types';
import { isMonth } from '../../words';
import { cardsOf } from './common';
import type { BranchCard } from './common';
import { RULE_FIELDS, readRule } from './measure';

/** 주소를 그대로 두었으면 좌표도 그대로 보낸다. 고쳤으면 비워 서버가 새로 찾게 한다. */
function originOf(address: string, old: Origin): Origin {
  const same = address === String(old.address || '');
  return { address, lat: same && old.lat != null ? old.lat : null, lng: same && old.lng != null ? old.lng : null };
}

/** 저장돼 있던 기준에, 칸에 적은 것을 그 달 기준으로 넣는다. */
function collectMeasure({ name, section, rules, latest }: BranchCard): MeasureSetting[] {
  const valueOf = (mark: string): string => section.querySelector<HTMLInputElement>(`[${mark}]`)?.value ?? '';
  const rule = readRule(section);
  const address = valueOf('data-ipb-addr').trim();
  const from = valueOf('data-ipb-from');
  const blank = RULE_FIELDS.every(([key]) => rule[key] === null);
  // 운영비용만 쓰는 지사
  if (blank && !address && !latest) return [...rules];
  for (const [key, label] of RULE_FIELDS) {
    if (rule[key] === null || Number.isNaN(rule[key])) throw new Error(`'${name}' 실측비 요금의 '${label}' 칸에 숫자를 적어 주세요.`);
  }
  if (!isMonth(from)) throw new Error(`'${name}' 실측비 요금의 적용 시작 달을 골라 주세요.`);
  const row = { from, origin: originOf(address, latest?.origin ?? {}), ...rule } as MeasureSetting;
  return [...rules.filter((one) => one.from !== from), row];
}

/** 이름마다의 지사 설정. 상자가 없으면 null 이고, 그때는 저장돼 있던 것을 그대로 다시 보낸다. */
export function collectBranches(form: ParentNode): Map<string, BranchSetting> | null {
  const box = form.querySelector('[data-ipb-box]');
  if (!box) return null;
  const branches = new Map<string, BranchSetting>();
  for (const section of box.querySelectorAll('[data-ip-branch]')) {
    const card = cardsOf.get(section) as BranchCard;
    const measure = collectMeasure(card);
    if (!measure.length && !card.fees.length) {
      throw new Error(`'${card.name}' 지사의 실측비 요금이나 운영비용을 넣어 주세요. 쓰지 않으려면 [지사에서 빼기]를 눌러 주세요.`);
    }
    branches.set(card.name, { measure, monthly_fee: card.fees });
  }
  return branches;
}
