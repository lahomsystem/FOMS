/** 한 달 시공비를 엑셀로 내려받는다. 실패하면 화면을 떠나지 않고 마감 띠 아래에 까닭을 보인다. */

import type { Envelope } from '../../../shell/api';
import { saveFile } from '../download';
import { OFFLINE } from '../server';
import { sayClosing } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';

const FAILED = '엑셀을 만들지 못했습니다. 잠시 뒤 다시 해 주세요.';

function decoded(name: string): string {
  try {
    return decodeURIComponent(name);
  } catch {
    return '';
  }
}

/** 서버가 붙인 파일 이름. 한글 이름은 `filename*` 에 들어 있다. */
function nameFrom(header: string): string {
  const korean = /filename\*=UTF-8''([^;]+)/i.exec(header)?.[1];
  return korean ? decoded(korean) : /filename="([^"]+)"/i.exec(header)?.[1] ?? '';
}

async function refusal(response: Response): Promise<string> {
  const body = await response.json().catch(() => null) as Envelope<unknown> | null;
  return body?.success === false && body.error ? String(body.error) : FAILED;
}

async function askExcel(url: string, month: string, worker: string): Promise<Response> {
  const query = new URLSearchParams({ month });
  if (worker) query.set('worker', worker);
  const response = await fetch(`${url}?${query.toString()}`, { credentials: 'same-origin' });
  if (!response.ok) throw new Error(await refusal(response));
  return response;
}

/** `worker` 를 주면 그 기사님 것만 받는다. */
export async function downloadExcel(tab: Tab, worker: string, button: HTMLButtonElement): Promise<void> {
  const { month } = tab.state;
  button.disabled = true;
  sayClosing(tab, '엑셀을 만드는 중입니다…');
  try {
    const response = await askExcel(tab.urls.export, month, worker);
    const spareName = `설치시공비_${month}${worker ? `_${worker}` : ''}.xlsx`;
    saveFile(await response.blob(), nameFrom(response.headers.get('Content-Disposition') ?? '') || spareName);
    sayClosing(tab, '');
    toast(tab.root, worker
      ? `${worker} 님 엑셀을 내려받았습니다.`
      : '엑셀을 내려받았습니다. 맨 앞 장은 모아 보기, 그 뒤로 사람마다 한 장씩입니다.');
  } catch (error) {
    sayClosing(tab, error instanceof TypeError ? OFFLINE : (error as Error).message, true);
  } finally {
    button.disabled = false;
  }
}
