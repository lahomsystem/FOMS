import { Html } from '../../shell/html';

/** 서버가 화면 틀로 그려 보낸 조각. 값은 틀이 이미 바꿔 넣었으니 그대로 화면에 넣는다. */
export async function serverPart(response: Response): Promise<Html> {
  return new Html(await response.text());
}
