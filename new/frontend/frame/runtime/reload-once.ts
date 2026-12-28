/** 셸로 다시 받아도 안 될 때 화면을 한 번만 새로 읽는다. 새로 읽어도 그대로인 브라우저에서 끝없이 되풀이하지 않게 한다. */
import { sessionNote } from './session-note';

const RELOAD_AGAIN_AFTER_MS = 60 * 1000;

interface Reloader {
  /** 같은 주소를 1분 안에 이미 새로 읽었으면 알리기만 한다. 저장소를 못 쓰면 새로 읽지 않는다. */
  reload(key: string): void;
  /** 화면이 제대로 나왔으니 다음에 다시 한 번 새로 읽을 수 있게 한다. */
  forget(): void;
}

function reloadedRecently(text: string | null, key: string): boolean {
  if (!text) return false;
  const cut = text.lastIndexOf('|');
  return text.slice(0, cut) === key && Date.now() - Number(text.slice(cut + 1)) < RELOAD_AGAIN_AFTER_MS;
}

/** `noStore` 는 저장소를 못 쓸 때, `gaveUp` 은 새로 읽어도 그대로일 때 콘솔에 남기는 글이다. */
export function reloadOnce(noteKey: string, noStore: string, gaveUp: string): Reloader {
  const note = sessionNote(noteKey, noStore);
  return {
    reload(key) {
      const last = note.read();
      if (last === undefined) return;
      if (reloadedRecently(last, key)) console.warn(gaveUp, key);
      else if (note.write(`${key}|${Date.now()}`)) window.location.reload();
    },
    forget() {
      if (note.read()) note.clear();
    },
  };
}
