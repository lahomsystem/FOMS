/** 올린 파일을 가리키는 열쇠와 미리 보기 주소. */

/** 바꾸지 않고 새로 더한다는 뜻으로 서버에 보내는 값. */
export const NEW = 'NEW';

const IMAGE = /\.(jpe?g|png|gif|webp)$/i;

export const isImage = (name: string): boolean => IMAGE.test(name);

/** 파일마다 붙이는 열쇠. 같은 파일을 두 번 올리면 몇 번째인지로 가른다. */
export function fileKeys(files: File[]): string[] {
  const seen = new Map<string, number>();
  return files.map(({ name, size, lastModified }) => {
    const base = [name, size, lastModified].join('|');
    const count = (seen.get(base) ?? 0) + 1;
    seen.set(base, count);
    return `${base}#${count}`;
  });
}

const urls = new Map<string, string>();

/** 올린 파일을 보여 줄 주소. 다시 그려도 그림이 깜박이지 않게 한 번 만든 것을 다시 쓴다. */
export function previewOf(key: string, file: File): string {
  const url = urls.get(key) ?? URL.createObjectURL(file);
  urls.set(key, url);
  return url;
}

/** 브라우저가 파일을 붙들고 있으므로, 뺀 파일의 주소는 돌려준다. */
export function keepPreviews(keys: string[]): void {
  [...urls].filter(([key]) => !keys.includes(key)).forEach(([key, url]) => {
    URL.revokeObjectURL(url);
    urls.delete(key);
  });
}
