/** 화면 아래에 잠깐 뜨는 알림. 알림을 띄우는 스크립트가 없는 화면에서는 아무것도 하지 않는다. */
import { ask } from '../shell/hub';

type ShowToast = (text: string, kind: 'error' | 'success') => void;

export function toast(text: string, kind: 'error' | 'success'): void {
  ask<ShowToast>('showToast')?.(text, kind);
}
