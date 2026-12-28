/** 펜으로 적어 저장한 최종 도면이 빠지는 전달이면 한 번 묻는다. 생산 · 시공 단계는 send.ts 의 확인 창이 묻는다. */

interface PenWarning {
  text: string;
  ident: string;
}

interface PenAnswer {
  success?: boolean;
  /** 서버가 되물었을 때 그만두었다. */
  cancelled?: boolean;
  message?: unknown;
  data?: { code?: string; warnings?: PenWarning[] } | null;
}

interface PenBody {
  /** 직원이 알고도 보내겠다고 한 도면의 열쇠. */
  ack_worked?: string[];
  [name: string]: unknown;
}

type Post = (body: PenBody) => Promise<PenAnswer | null>;

/** `post` 로 보낸다. 서버가 되물으면 그 글로 묻고, 보내겠다고 하면 물어본 도면을 실어 다시 보낸다. */
export async function send(post: Post, body: PenBody): Promise<PenAnswer | null> {
  const answer = await post(body);
  if (answer?.success === true || answer?.data?.code !== 'PEN_FINAL_LOST') return answer;
  const warnings = answer.data.warnings ?? [];
  if (!window.confirm(`${warnings.map(({ text }) => text).join('\n')}\n\n그래도 보낼까요?`)) {
    return { success: false, cancelled: true, message: '' };
  }
  return post({ ...body, ack_worked: [...body.ack_worked ?? [], ...warnings.map(({ ident }) => ident)] });
}
