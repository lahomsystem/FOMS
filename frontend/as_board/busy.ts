/** 저장하는 동안 같은 단추나 칸이 다시 눌리지 않게 막는다. */

export const isBusy = (owner: HTMLElement): boolean => owner.dataset.busy === '1';

/** `owner` 를 막고 일을 한 뒤 푼다. 일하다 화면에서 사라진 요소를 푸는 것은 해가 없다. */
export async function whileBusy(
  owner: HTMLElement,
  button: HTMLButtonElement | null,
  work: () => Promise<void>,
  failed: (error: unknown) => void,
): Promise<void> {
  owner.dataset.busy = '1';
  if (button) button.disabled = true;
  try {
    await work();
  } catch (error) {
    failed(error);
  } finally {
    owner.dataset.busy = '';
    if (button) button.disabled = false;
  }
}
