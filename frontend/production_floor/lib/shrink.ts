/** 올리기 전에 사진을 줄인다. */

import { ask } from '../../shell/hub';

type Shrink = (file: File, options: { quality: number; pngToJpeg: boolean }) => Promise<File>;

/** 주문 화면과 같은 공용 스크립트로 줄인다. 줄이지 못하면 원본을 올린다. */
export async function shrink(file: File): Promise<File> {
  const compress = ask<Shrink>('compressImageFile');
  return compress ? compress(file, { quality: 0.8, pngToJpeg: true }).catch(() => file) : file;
}
