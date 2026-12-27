/** 새 마법사의 몸통을 옛 `init` 의 차례대로 켠다. 단추에 듣기를 거는 일은 하지 않는다. `openWizard` 로 화면을 띄운 뒤에 부른다. */
import { answered } from './old-wizard';

export async function runNew(): Promise<void> {
  const [els, stage, form, load, config] = await Promise.all([
    import('../../../frontend/drawing_wizard/core/els'),
    import('../../../frontend/drawing_wizard/core/stage'),
    import('../../../frontend/drawing_wizard/core/form-layout'),
    import('../../../frontend/drawing_wizard/core/load'),
    import('../../../frontend/drawing_wizard/core/config'),
  ]);
  els.cacheDom();
  stage.createKonva();
  if (config.UI === 'v1') {
    form.cacheLayoutEls();
    form.buildDividers();
  }
  load.load();
  await answered();
}
