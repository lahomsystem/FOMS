/** 휴지통 목록의 전체 고르기와 옵션 펼치기, 복원 전에 다시 묻기. */

/**
 * 목록의 전체 고르기와 옵션 펼치기를 묶는다. 휴지통 주소를 처음부터 열었을 때만 쓴다.
 * 다른 화면에서 메뉴로 들어온 때는 전부터 동작하지 않았다.
 */
function bindTrashList(): void {
  const selectAllTrashCheckbox = document.getElementById('select-all-trash') as HTMLInputElement | null;
  const orderCheckboxes = document.querySelectorAll<HTMLInputElement>('.trash-order-checkbox');

  if (selectAllTrashCheckbox) {
    selectAllTrashCheckbox.addEventListener('change', function () {
      orderCheckboxes.forEach(checkbox => {
        checkbox.checked = selectAllTrashCheckbox.checked;
      });
    });
  }

  // 옵션 토글 로직 (요약/상세 보기)
  document.querySelectorAll('.options-cell').forEach(cell => {
    const summary = cell.querySelector<HTMLElement>('.options-summary');
    const full = cell.querySelector<HTMLElement>('.options-full');
    const toggleButtons = cell.querySelectorAll<HTMLElement>('.toggle-options');

    if (summary && full) {
      // 처음에는 상세와 토글 단추를 숨기고 요약만 보인다.
      summary.style.display = 'inline-block';
      full.style.display = 'none';
      toggleButtons.forEach(btn => btn.style.display = 'none');

      summary.addEventListener('click', function (e) {
        e.stopPropagation();
        const isFullVisible = full.style.display === 'block';
        full.style.display = isFullVisible ? 'none' : 'block';
        summary.style.display = isFullVisible ? 'inline-block' : 'none';
      });
      // 상세를 누르면 다시 요약으로 돌아간다.
      full.addEventListener('click', function (e) {
        e.stopPropagation();
        full.style.display = 'none';
        summary.style.display = 'inline-block';
      });
    }
  });
}

/** 단추에 적힌 글로 한 번 더 묻고, 아니라고 하면 제출을 막는다. */
function onConfirmClick(event: Event): void {
  const target = event.target as Element;
  const button = target.closest<HTMLElement>('[data-otrash-confirm]');
  if (button && !window.confirm(button.dataset.otrashConfirm)) event.preventDefault();
}

const started = new WeakSet<HTMLElement>();

/** 휴지통 화면을 켠다. 같은 화면에 두 번 불러도 한 번만 묶는다. */
export function startTrashPage(root: HTMLElement): void {
  if (started.has(root)) return;
  started.add(root);
  root.addEventListener('click', onConfirmClick);

  // 이 표시는 화면을 통째로 열 때만 그려진다. 한 번 쓰고 지운다.
  const fullLoad = document.querySelector('[data-otrash-full-load]');
  if (!fullLoad) return;
  fullLoad.remove();
  bindTrashList();
}
