/** 새 마법사를 화면이 싣는 그대로 켠다. `openWizard` 로 화면을 띄운 뒤에 부른다. */
import { answered } from './old-wizard';

export async function runNew(): Promise<void> {
  await import('../../../frontend/drawing_wizard/main');
  await answered();
}
