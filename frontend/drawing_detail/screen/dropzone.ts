/** 파일을 끌어 놓거나 붙여넣는 칸. */
import { addFiles, pastedFiles, setFiles, tellChange } from './file-input';
import { notify } from './notice';
import { byId } from './page';

/** 파일 고르는 창이 닫힌 뒤에도 바로 붙여넣을 수 있게 칸으로 초점을 되돌리는 때. */
const FOCUS_AFTER = 250;
const PASTED_FOR = 800;

function light(zone: HTMLElement, isOn: boolean): void {
  zone.classList.toggle('border-primary', isOn);
  zone.classList.toggle('shadow-sm', isOn);
  zone.style.borderColor = isOn ? '#0d6efd' : '#adb5bd';
  zone.style.backgroundColor = isOn ? '#e7f1ff' : '';
}

function drop(zone: HTMLElement, input: HTMLInputElement, event: DragEvent): void {
  event.preventDefault();
  light(zone, false);
  const files = event.dataTransfer?.files ?? [];
  if (!files.length) return;
  if (setFiles(input, files)) tellChange(input);
  else notify('드롭한 파일을 첨부 입력에 추가하지 못했습니다.', 'error');
}

function paste(zone: HTMLElement, input: HTMLInputElement, event: ClipboardEvent): void {
  const files = pastedFiles(event);
  if (!files.length) return;
  event.preventDefault();
  if (!addFiles(input, files)) {
    notify('붙여넣은 파일을 첨부 입력에 추가하지 못했습니다.', 'error');
    return;
  }
  light(zone, true);
  notify(`붙여넣은 파일 ${files.length}개가 추가되었습니다.`, 'success');
  setTimeout(() => light(zone, false), PASTED_FOR);
}

function pick(zone: HTMLElement, input: HTMLInputElement, { target }: MouseEvent): void {
  if (target instanceof Element && target.closest('button,a,input,select,textarea')) return;
  const focus = (): void => zone.focus({ preventScroll: true });
  focus();
  input.click();
  setTimeout(focus, FOCUS_AFTER);
}

export function startDropzone(zoneId: string, inputId: string): void {
  const zone = byId(zoneId);
  const input = byId<HTMLInputElement>(inputId);
  if (!zone || !input) return;
  const lightOn = (isOn: boolean) => (event: Event): void => {
    event.preventDefault();
    light(zone, isOn);
  };
  zone.addEventListener('click', (event) => pick(zone, input, event));
  zone.addEventListener('dragover', lightOn(true));
  zone.addEventListener('dragleave', lightOn(false));
  zone.addEventListener('drop', (event) => drop(zone, input, event));
  zone.addEventListener('paste', (event) => paste(zone, input, event));
  zone.addEventListener('focus', () => light(zone, true));
  zone.addEventListener('blur', () => light(zone, false));
}
