/** 펜 도면이 빠질 때 묻고 보내는 함수를 전달 창 · 마법사 · 태블릿 목록에 내놓는다. */
import { offer } from '../../shell/hub';
import { send } from './pen-final';

if (!window.FomsPenFinal) offer('FomsPenFinal', { send }, { forOldScripts: true });

declare global {
  interface Window {
    FomsPenFinal?: { send: typeof send };
  }
}
