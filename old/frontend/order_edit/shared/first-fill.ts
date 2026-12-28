/**
 * 저장된 주문의 값을 주문서에 처음 채우는 일을 적어 둔다.
 *
 * 화면을 먼저 한 번 보여 준 뒤에 채우므로 문서를 다 읽었을 때는 칸이 아직 비어 있다. 채운 값을 읽어야 하는 일은 여기서 기다린다.
 */

/** 가려진 탭에서는 화면을 그리지 않아 채우는 일도 멈춘다. 이만큼 지나면 더 기다리지 않는다. */
const WAIT_MS = 1000;

let filling: Promise<void> | null = null;

export function rememberFirstFill(work: Promise<void>): void {
    filling = work.finally(() => {
        filling = null;
    });
}

/** 채우는 중이면 끝난 뒤에, 아니면 바로 한다. 채우지 못했어도 한다. */
export function afterFirstFill(run: () => void): void {
    if (!filling) {
        run();
        return;
    }
    const waited = new Promise<void>((resolve) => {
        window.setTimeout(resolve, WAIT_MS);
    });
    void Promise.race([filling, waited]).finally(run);
}
