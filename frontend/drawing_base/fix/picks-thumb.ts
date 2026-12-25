/** 바꿀 도면 고르기에 보이는 작은 그림. */

const IMAGE = /\.(jpe?g|png|gif|webp)$/i;

/** 작은 그림 칸. 그림 파일이 아니면 확장자를 적는다. */
export function thumbBox(src: string, name: string): HTMLElement {
  const box = document.createElement('span');
  box.className = 'dfx-thumb';
  box.title = name;
  if (src && IMAGE.test(name)) {
    const img = document.createElement('img');
    img.src = src;
    img.alt = name;
    img.loading = 'lazy';
    img.decoding = 'async';
    box.appendChild(img);
  } else {
    box.textContent = (/\.([a-z0-9]+)$/i.exec(name)?.[1] ?? '파일').toUpperCase();
  }
  return box;
}

/** 올린 파일의 미리 보기 주소. 브라우저가 파일을 붙들고 있으므로 빠진 파일의 주소는 돌려준다. */
export class FilePreviews {
  private readonly urls = new Map<string, string>();

  thumbOf(file: File, key: string): HTMLElement {
    if (!this.urls.get(key) && IMAGE.test(file.name)) {
      try {
        this.urls.set(key, URL.createObjectURL(file));
      } catch {
        this.urls.set(key, '');
      }
    }
    return thumbBox(this.urls.get(key) || '', file.name);
  }

  keepOnly(keys: string[]): void {
    this.urls.forEach((url, key) => {
      if (keys.includes(key)) return;
      URL.revokeObjectURL(url);
      this.urls.delete(key);
    });
  }
}
