/** 바꿀 도면 고르기를 옛 스크립트에 내놓는다. */
import { offer } from '../../shell/hub';
import { create, fileKeys, NEW } from './picks';

const picks = { create, fileKeys, NEW };

declare global {
  interface Window {
    FomsFixPicks?: typeof picks;
  }
}

if (!window.FomsFixPicks) offer('FomsFixPicks', picks, { forOldScripts: true });
