/** 기사님 폰에 보일 범위, 사무실 전화번호, 돈 드리는 날. 설정 화면의 다른 칸과 함께 저장한다. */

import { add, make } from '../dom';
import type { Child } from '../dom';
import { textInput } from '../fields';
import type { PhoneLevel, Settings } from '../types';
import { button, marked, settingBox, valueOf } from './kit';

const RADIO_NAME = 'foms-settle-ip-phone-visibility';

interface Level {
  value: PhoneLevel;
  title: string;
  shown: readonly string[];
  /** 이 범위에서는 보이지 않아 줄을 그어 보이는 것. */
  missing?: readonly string[];
}

const LEVELS: readonly Level[] = [
  {
    value: 'off',
    title: '안 보임',
    shown: ["기사님 폰에서 '내 시공비' 화면과 홈의 금액 칸이 사라집니다", '문의와 문의 답 알림도 멈춥니다', '이 정산 화면은 그대로입니다'],
  },
  {
    value: 'daily',
    title: '일 마감한 날만',
    shown: ['회계팀이 일 마감한 날의 한 일과 금액만 보입니다', '일 마감을 풀면 그날은 다시 사라집니다'],
    missing: ['마감하지 않은 날', '1자 단가 · 세금 줄 · 가불'],
  },
  {
    value: 'basic',
    title: '한 일 · 금액만',
    shown: ['날짜별로 한 일(제품 · 주문 번호 · 자수)', '줄마다 금액 · 이번 달 합계 · 받으실 돈'],
    missing: ['1자 단가', '같이 시공 나누기 전 자수(÷ 몇 명)', '소득세 · 지방소득세 · 부가세 줄'],
  },
  {
    value: 'all',
    title: '전부',
    shown: ["'한 일 · 금액만'에 있는 것 모두", '1자 단가', '같이 시공 나누기 전 자수와 내 몫', '세금 줄(소득세 · 지방소득세 · 부가세)'],
  },
];

function levelOption({ value, title, shown, missing = [] }: Level, picked: PhoneLevel): HTMLLabelElement {
  const radio = make('input');
  radio.type = 'radio';
  radio.name = RADIO_NAME;
  radio.value = value;
  radio.checked = value === picked;
  radio.setAttribute('data-ip-phone-vis', '1');
  return add(
    make('label', `s-ip-ph-opt${value === picked ? ' is-on' : ''}`),
    add(make('b', 's-ip-ph-opt-ttl'), radio, make('span', '', title)),
    add(make('ul', 's-ip-ph-list'), ...shown.map((text) => make('li', '', text)), ...missing.map((text) => make('li', 's-ip-ph-no', text))),
  );
}

/** 고른 범위의 상자에만 테두리를 두른다. */
function levelChoices(picked: PhoneLevel): HTMLDivElement {
  const box = add(make('div', 's-ip-ph-lvl'), ...LEVELS.map((level) => levelOption(level, picked)));
  box.addEventListener('change', () => {
    for (const option of box.querySelectorAll('.s-ip-ph-opt')) {
      option.classList.toggle('is-on', !!option.querySelector('input')?.checked);
    }
  });
  return box;
}

const note = (text: string): HTMLSpanElement => make('span', 's-ip-ph-note', text);

function line(name: string, inputId: string, ...children: readonly Child[]): HTMLDivElement {
  const label = make('label', 's-ip-ph-fl', name);
  if (inputId) label.htmlFor = inputId;
  return add(make('div', 's-ip-ph-row'), label, ...children);
}

function officeLine(office: string): HTMLDivElement {
  const box = marked(textInput(office), 'data-ip-phone', '사무실 전화번호');
  box.id = 'foms-settle-ip-phone-office';
  box.inputMode = 'tel';
  box.classList.add('s-ip-ph-in');
  return line('사무실 전화번호', box.id, box, note('비워 두면 기사님 폰에 [사무실에 전화하기] 단추가 안 보입니다.'));
}

function payDayLine(day: number | null | undefined): HTMLDivElement {
  const box = marked(textInput(day), 'data-ip-payday', '돈 드리는 날(매달 몇 일)');
  box.id = 'foms-settle-ip-phone-payday';
  box.inputMode = 'numeric';
  box.classList.add('s-ip-ph-in', 's-ip-ph-in--day');
  return line('돈 드리는 날', '', add(make('span', 's-ip-ph-day'), '매달 ', box, ' 일'), note("비워 두면 날짜 없이 '돈 드림'만 보입니다."));
}

export function phoneBox({ phone_level: level, office_phone: office, pay_day: day }: Settings): HTMLElement {
  const box = settingBox(
    '⑥ 기사님 폰에 보일 범위',
    "기사님이 폰 '내 시공비'에서 볼 수 있는 범위입니다. '한 일 · 금액만'과 '전부'는 마감 전에도 숫자가 보입니다. 모든 기사님에게 똑같이 적용됩니다.",
    's-ip-set-box--wide s-ip-ph',
  );
  box.setAttribute('data-ip-phone-box', '1');
  return add(
    box,
    levelChoices(LEVELS.find(({ value }) => value === level)?.value ?? 'daily'),
    officeLine(office || ''),
    payDayLine(day),
    add(make('div', 's-ip-ph-foot'), button('저장', 'data-ip-save', { tone: 'pri' }), note('저장하면 기사님 폰에 바로 반영됩니다.')),
  );
}

/** 빈칸이면 날짜를 정하지 않은 것이라 null 이다. */
function payDayOf(text: string): number | null {
  if (text === '') return null;
  const day = /^\d{1,2}$/.test(text) ? Number(text) : NaN;
  if (day >= 1 && day <= 31) return day;
  throw new Error('돈 드리는 날은 1일부터 31일까지 숫자로 적어 주세요.');
}

export function collectPhone(form: ParentNode): Pick<Settings, 'phone_level' | 'office_phone' | 'pay_day'> {
  const picked = form.querySelector<HTMLInputElement>('[data-ip-phone-vis]:checked');
  return {
    phone_level: (picked?.value ?? 'daily') as PhoneLevel,
    office_phone: valueOf(form, 'data-ip-phone'),
    pay_day: payDayOf(valueOf(form, 'data-ip-payday')),
  };
}
