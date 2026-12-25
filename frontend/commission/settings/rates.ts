/** 요율의 꼴과 읽고 쓰는 법. 화면에는 % 로 보이고, 서버와는 100분의 1% 를 1 로 센 정수로 주고받는다. */

import { need } from '../lib/dom';

export interface Rate {
  lahom_bp: number; // noqa: FOMS1 — 서버와 주고받는 칸 이름
  haud_bp: number;
  personal_bp: number;
}

export interface MonthlyRate extends Rate {
  effective_month: string;
  at?: string;
}

export const RATE_KEYS = ['lahom_bp', 'haud_bp', 'personal_bp'] as const; // noqa: FOMS1 — 서버와 주고받는 칸 이름
const RATE_FIELDS = ['lahom', 'haud', 'personal'] as const; // noqa: FOMS1 — 서버와 주고받는 칸 이름
const MOST = 10000;

/** 소수 둘째 자리까지 적고, 끝에 붙은 0 은 지운다. */
export function percentText(bp: number): string {
  return `${Number((bp / 100).toFixed(2))}%`;
}

/** 직원이 적은 % 를 정수로 바꾼다. 소수 둘째 자리까지만 받고, 잘못 적었으면 null 이다. */
function readPercent(text: string): number | null {
  const value = text.trim();
  if (!/^\d{1,3}(\.\d{1,2})?$/.test(value)) return null;
  const bp = Math.round(parseFloat(value) * 100);
  return bp <= MOST ? bp : null;
}

/** 요율 세 칸을 읽는다. 잘못 적은 칸이 있으면 그 칸 앞에 적힌 이름을 넣어 직원에게 보일 글을 돌려준다. */
export function readRates(form: HTMLFormElement): Rate | string {
  const values: number[] = [];
  for (const name of RATE_FIELDS) {
    const box = need<HTMLInputElement>(form, `[name="${name}"]`);
    const bp = readPercent(box.value);
    const label = box.closest('label')?.textContent?.trim().replace('(%)', '') ?? '';
    if (bp === null) return `${label} 요율을 0 에서 100 사이 숫자로 적어 주세요(소수 둘째 자리까지).`;
    values.push(bp);
  }
  const [own = 0, haud = 0, personal = 0] = values;
  return { lahom_bp: own, haud_bp: haud, personal_bp: personal }; // noqa: FOMS1 — 서버와 주고받는 칸 이름
}
