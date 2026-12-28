/** 확정 도면 펜 화면이 띄우는 글. */
const PDF_ONLY_FILE = '그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요.';

export const TEXT = {
  save: '최종 도면으로 저장',
  saving: '저장 중…',
  saved: '최종 도면으로 저장했어요.',
  allDone: '모든 도면을 저장했어요. 화면을 새로 읽어요.',
  pdf: PDF_ONLY_FILE,
  offline: '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.',
  loadFail: '도면을 받지 못했어요. 잠시 뒤 다시 눌러 주세요.',
  noteFail: '전에 쓴 기록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.',
  erase: '닿은 선이나 글은 통째로 지워져요. 크기는 옆에서 고를 수 있어요.',
  tooLarge: '기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.',
};

const SAVE_FAILED = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';

/** 서버가 까닭을 글로 적지 않고 부호만 줬을 때 보이는 글. */
const REFUSED: Record<string, string | undefined> = {
  PEN_FORBIDDEN: '도면팀만 최종 도면을 저장할 수 있어요.',
  NOT_FINAL_STEP: '지금은 최종 도면을 저장하는 단계가 아니에요. 화면을 새로 읽어 주세요.',
  NOTE_CHANGED: '다른 곳에서 도면이 바뀌었어요. 화면을 새로 읽어 주세요.',
  DRAWING_NOT_CURRENT: '도면이 바뀌었어요. 화면을 새로 읽어 주세요.',
  NOT_AN_IMAGE: PDF_ONLY_FILE,
  BAD_REQUEST: '보낸 값이 올바르지 않아요.',
  NOTE_TOO_LARGE: TEXT.tooLarge,
  SAVE_FAILED,
};

/** 저장을 거절한 서버의 답. */
export interface Refusal {
  error?: unknown;
  message?: unknown;
  code?: string;
  data?: { code?: string } | null;
}

/** 거절한 까닭. 서버 오류처럼 까닭이 글이 아니면 이 화면의 글을 쓴다. */
export function refusalText({ error, message, code, data }: Refusal): string {
  const text = [error, message].find((reason): reason is string => typeof reason === 'string' && reason !== '');
  return text ?? REFUSED[data?.code || code || ''] ?? SAVE_FAILED;
}
