/** 지금 보는 화면을 서버에서 새로 받는다. */
import { shell } from '../../shell/bridges/shell';

/** 셸이 있으면 본문만, 없으면 문서를 통째로 새로 받는다. */
export function reloadScreen(): void {
  const erpShell = shell();
  if (typeof erpShell?.navigateByShell !== 'function') {
    window.location.reload();
    return;
  }
  const { pathname, search, hash } = window.location;
  void erpShell.navigateByShell(pathname + search + hash, { bypassCache: true });
}
