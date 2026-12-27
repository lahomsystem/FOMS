/** 계산기 서버의 답을 읽는다. 이 서버는 내용을 `data` 에 담지 않고 답의 바깥 칸에 늘어놓는다. */

export interface Answer {
  success?: boolean;
  message?: string;
  error?: string;
}

/** 서버가 거절했으면 그 까닭을 던진다. 까닭이 없으면 상태 번호를 적는다. */
export async function readAnswer<T extends object>(response: Response): Promise<T & Answer> {
  // JSON 이 아닌 답(서버가 넘어졌을 때의 화면)은 빈 답으로 보고 상태 번호로 알린다.
  const body = await response.json().catch(() => ({})) as T & Answer;
  if (!response.ok) throw new Error(body.message || body.error || `HTTP ${response.status}`);
  return body;
}

/** 던져진 오류의 글. 글이 없으면 `fallback` 이다. */
export function textOf(error: unknown, fallback: string): string {
  return (error instanceof Error && error.message) || fallback;
}
