/** 안내 글과 입력 확인을 Alpine 에 올린다. Alpine 이 켜질 때 찾으므로 Alpine 보다 먼저 싣는다. */

import { ask, offer } from '../../shell/hub';
import { alpine, fomsConsumeFlashToast, toastStore } from './toast';

interface Validation {
  errors: Record<string, string>;
  clear(field: string): void;
  set(field: string, message: string): void;
  has(field: string): boolean;
}

const wizardValidation = (): Validation => ({
  errors: {},
  clear(field) {
    if (this.errors[field]) delete this.errors[field];
  },
  set(field, message) {
    this.errors[field] = message;
  },
  has(field) {
    return Boolean(this.errors[field]);
  },
});

/** 화면 조각에도 들어 있어 한 문서에서 여러 번 돌 수 있다. 옛 스크립트가 한 일도 다시 하지 않는다. */
function once(mark: string, act: () => void): void {
  if (ask(mark)) return;
  offer(mark, true, { forOldScripts: true });
  act();
}

once('__FOMS_ALPINE_STORE_BOUND', () => {
  document.addEventListener('alpine:init', () => {
    alpine()?.store('fomsToast', toastStore);
    alpine()?.data('fomsWizardValidation', wizardValidation);
  });
});

once('__FOMS_ALPINE_FLASH_BOUND', () => {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fomsConsumeFlashToast);
  else fomsConsumeFlashToast();
});
