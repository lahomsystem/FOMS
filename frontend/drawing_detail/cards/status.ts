/** 카드 아래의 안내 줄에 글을 적는다. 글이 비었으면 줄을 감춘다. */
export function writeStatus(line: Element | null | undefined, text: string, isGood: boolean): void {
  if (!line) return;
  line.textContent = text;
  line.classList.toggle('d-none', !text);
  line.classList.toggle('text-success', isGood);
  line.classList.toggle('text-danger', !isGood);
}
