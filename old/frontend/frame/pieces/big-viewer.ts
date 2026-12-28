/** 휴대폰과 터치 태블릿에서는 사진을 공용 크게 보기 창으로 연다. */
import { ask } from '../../shell/hub';

export interface Photo {
  view_url: string;
  download_url: string;
  filename: string;
}

export function usesBigViewer(): boolean {
  return Boolean(ask<() => boolean>('fomsIsMobileImageViewer')?.());
}
