/** 서버가 주는 답의 모양. 화면 조각이 쓰는 칸만 적는다. */

export type TaxType = 'WITHHOLD_3_3' | 'VAT_10' | 'NONE' | 'UNSET';

/** 하루에 간 현장. 옛 달의 자료에는 글로 들어 있다. */
export type Site = string | number | {
  order_id?: number;
  address?: string;
  name?: string;
  label?: string;
};

/** 한 사람의 하루. */
export interface Day {
  day: string;
  min_units?: number | string | null;
  sites?: Site[];
}

/** 한 달에 일한 한 사람. */
export interface Person {
  worker: string;
  worker_key: string;
  pay?: number | null;
  pay_after_advance?: number | null;
  days?: Day[];
}

/** 한 달 화면의 답. */
export interface Month {
  closed?: boolean;
  /** 0 이면 단가와 기사님을 아직 한 번도 저장하지 않았다. */
  settings_version?: number;
  people?: Person[];
}

/** 한 해에 일한 한 사람. */
export interface YearPerson {
  name: string;
}

/** 한 해 화면의 답. */
export interface Year {
  people?: YearPerson[];
}
