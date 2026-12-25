/** 출고 설정 화면을 켜는 차례. */
import { startLogos } from './logos';
import { startRows } from './new-row';
import { startSaving } from './save';

export function startSetup(screen: HTMLElement): void {
  startRows(screen);
  startSaving(screen);
  startLogos(screen);
}
