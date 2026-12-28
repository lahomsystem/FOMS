/** 파일 칸에 끌어 놓거나 붙여넣은 파일을 넣는다. */

const EXTENSIONS: Record<string, string | undefined> = {
  'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/gif': 'gif', 'application/pdf': 'pdf',
};

const twoDigits = (value: number): string => String(value).padStart(2, '0');

/** 화면을 찍어 붙여넣은 그림에는 이름이 없다. 붙여넣은 때로 이름을 짓는다. */
function nameOf(file: File, index: number): string {
  if (file.name) return file.name;
  const now = new Date();
  const parts = [now.getMonth() + 1, now.getDate(), now.getHours(), now.getMinutes(), now.getSeconds()];
  const suffix = index > 0 ? `-${index + 1}` : '';
  return `clipboard-${now.getFullYear()}${parts.map(twoDigits).join('')}${suffix}.${EXTENSIONS[file.type.toLowerCase()] ?? 'png'}`;
}

function named(file: File, index: number, otherType: string): File {
  const name = nameOf(file, index);
  if (file.name === name) return file;
  try {
    return new File([file], name, { type: file.type || otherType || 'application/octet-stream', lastModified: Date.now() });
  } catch {
    // 파일을 새로 만들 수 없는 브라우저에서는 이름 없는 채로 올린다.
    return file;
  }
}

export function pastedFiles({ clipboardData }: ClipboardEvent): File[] {
  const files: File[] = [];
  for (const item of Array.from(clipboardData?.items ?? [])) {
    const file = item.kind === 'file' ? item.getAsFile() : null;
    if (file) files.push(named(file, files.length, item.type));
  }
  return files;
}

/** 칸의 파일을 `files` 로 바꾼다. 브라우저가 막으면 거짓이다. */
export function setFiles(input: HTMLInputElement, files: ArrayLike<File>): boolean {
  if (typeof DataTransfer !== 'function') return false;
  try {
    const box = new DataTransfer();
    Array.from(files).forEach((file) => box.items.add(file));
    input.files = box.files;
    return true;
  } catch {
    // 고른 파일을 스크립트가 바꾸지 못하게 하는 브라우저다. 부른 쪽이 직원에게 알린다.
    return false;
  }
}

export function tellChange(input: HTMLInputElement): void {
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

/** 이미 고른 파일 뒤에 더한다. */
export function addFiles(input: HTMLInputElement, files: File[]): boolean {
  if (!setFiles(input, [...Array.from(input.files ?? []), ...files])) return false;
  tellChange(input);
  return true;
}
