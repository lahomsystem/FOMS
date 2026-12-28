/** 까닭을 받는 공용 창(foms-reason-sheet.js)을 연다. */

export interface ReasonOptions {
  title: string;
  /** 확인 단추의 글. 없으면 '확인'. */
  actionLabel?: string;
  /** 고를 까닭. 없으면 글만 적게 한다. */
  reasons?: { code: string; label: string }[] | null;
  detailLabel?: string;
  detailPlaceholder?: string;
  /** 제목 아래 안내. `**굵게**` 와 줄바꿈을 쓸 수 있다. */
  notice?: string;
  /** 켜면 글을 적어야 확인할 수 있다. */
  requireDetail?: boolean;
  /** 확인을 눌렀을 때만 부른다. 고를 까닭이 없었으면 `reason` 은 빈 글이다. */
  onSubmit: (reason: string, detail: string) => void;
}

type WithSheet = Window & { FomsReasonSheet?: { open(options: ReasonOptions): void } };

/** 창을 열었으면 true. 스크립트나 창의 틀이 이 화면에 없으면 false 이고, 대신 무엇을 할지는 부르는 쪽이 정한다. */
export function askReason(options: ReasonOptions): boolean {
  const sheet = (window as WithSheet).FomsReasonSheet;
  if (!sheet || !document.querySelector('[data-foms-reason-sheet]')) return false;
  sheet.open(options);
  return true;
}
