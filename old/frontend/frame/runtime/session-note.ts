/** 새로 읽기를 되풀이하지 않으려고 이 탭에 남기는 표식. */
export interface SessionNote {
  /** 남긴 글. 남긴 적이 없으면 null, 저장소를 쓸 수 없으면 undefined 다. */
  read(): string | null | undefined;
  /** 남겼으면 true. 남기지 못했는데 새로 읽으면 끝없이 되풀이할 수 있으므로 부르는 쪽은 멈춰야 한다. */
  write(text: string): boolean;
  clear(): void;
}

/** 저장소를 쓸 수 없는 브라우저에서는 `warning` 을 콘솔에 한 번만 남긴다. */
export function sessionNote(key: string, warning: string): SessionNote {
  let warned = false;

  function attempt<T>(act: (store: Storage) => T): T | undefined {
    try {
      return act(window.sessionStorage);
    } catch (error) {
      if (!warned) console.warn(warning, error);
      warned = true;
      return undefined;
    }
  }

  return {
    read: () => attempt((store) => store.getItem(key)),
    write: (text) => attempt((store) => { store.setItem(key, text); return true; }) ?? false,
    clear: () => { attempt((store) => store.removeItem(key)); },
  };
}
