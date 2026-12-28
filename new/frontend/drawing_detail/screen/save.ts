/** 상세 화면의 저장을 보내고, 받아들였으면 이 주문의 화면을 다시 연다. */
import { reasonText } from '../../shell/api';
import { notify } from './notice';
import { reopen } from './page';

interface Words {
  done: string;
  refused: string;
  /** 연결이 끊겼거나 답을 읽지 못했을 때. */
  cut: string;
}

interface Answer {
  success?: boolean;
  message?: unknown;
}

/** 서버의 답을 알린다. 받아들였으면 화면을 옮긴다. */
export async function tellAnswer(response: Response, { done, refused }: Omit<Words, 'cut'>, reopenPage: () => void): Promise<void> {
  const answer = await response.json() as Answer;
  if (!answer.success) {
    notify(reasonText(answer.message) || refused, 'error');
    return;
  }
  notify(reasonText(answer.message) || done, 'success');
  reopenPage();
}

export async function saveAndReopen(request: () => Promise<Response>, orderId: number, tab: 'timeline' | 'requests', words: Words): Promise<void> {
  try {
    await tellAnswer(await request(), words, () => reopen(orderId, tab));
  } catch (error) {
    console.error(error);
    notify(words.cut, 'error');
  }
}
