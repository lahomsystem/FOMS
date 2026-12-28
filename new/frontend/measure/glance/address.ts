/** 화면을 다시 받지 않고 주소의 물음표 뒤만 고친다. */
import { shell } from '../../shell/bridges/shell';

export function changeQuery(change: (params: URLSearchParams) => void): void {
  try {
    const url = new URL(window.location.href);
    change(url.searchParams);
    window.history.replaceState(window.history.state, '', url.pathname + url.search + url.hash);
    // 셸은 지금 그린 화면의 주소를 기억해 두고, 뒤로 가기 때 화면을 다시 받을지를 그 주소로 정한다.
    shell()?.syncRenderedUrl();
  } catch (error) {
    // 주소를 못 고쳐도 화면은 그대로 쓸 수 있다.
    console.warn('주소를 고치지 못했습니다.', error);
  }
}

export function readQuery(name: string): string {
  return new URLSearchParams(window.location.search).get(name) || '';
}
