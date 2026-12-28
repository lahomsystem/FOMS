/**
 * 사진을 올리기 직전에 줄인다. 직원 화면과 같은 공용 스크립트(upload-progress.js)에 같은 품질로 맡긴다.
 * 동영상 · PDF · 작은 사진은 그 스크립트가 그대로 돌려준다.
 */
import { ask } from '../../shell/hub';

type Shrink = (file: File, options: { quality: number; pngToJpeg: boolean }) => Promise<File>;

/** 붙여넣은 큰 PNG 는 JPG 로 바꿔 줄인다. 도면 초안(`photo: false`)은 선이 뭉개지지 않게 PNG 로 둔다. 줄이지 못하면 원본을 돌려준다. */
export async function shrinkFile(file: File, { photo = true }: { photo?: boolean } = {}): Promise<File> {
  const shrink = ask<Shrink>('compressImageFile');
  if (!shrink) return file;
  return shrink(file, { quality: 0.8, pngToJpeg: photo }).catch(() => file);
}

/** 폼에 적은 것을 그대로 담되 사진만 줄여서 담는다. */
export async function shrinkForm(form: HTMLFormElement): Promise<FormData> {
  const shrunk = new FormData();
  for (const [key, value] of Array.from(new FormData(form))) {
    if (value instanceof File && value.size) {
      const small = await shrinkFile(value);
      shrunk.append(key, small, small.name);
    } else {
      shrunk.append(key, value);
    }
  }
  return shrunk;
}
