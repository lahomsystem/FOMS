/** 날짜 칸과 시각 칸에 넣는 글. 세계 표준시로 바꾸면 하루가 밀릴 수 있어 쓰는 사람의 시각을 그대로 쓴다. */
const twoDigits = (value: number): string => String(value).padStart(2, '0');

export const today = (now: Date): string => [now.getFullYear(), twoDigits(now.getMonth() + 1), twoDigits(now.getDate())].join('-');

export const timeNow = (now: Date): string => `${twoDigits(now.getHours())}:${twoDigits(now.getMinutes())}`;
