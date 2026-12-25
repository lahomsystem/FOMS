/** 그림으로 저장할 실측 표를 구한다. 태블릿 가로 화면에는 표가 없어서 서버에서 한 번 더 받는다. */
import { apply } from '../board/manager-rows';

/** 저장할 표, 그 표가 든 문서. */
export type ExportSource = { table: HTMLTableElement; doc: Document };

const LOAD_FAILED = '실측 표를 불러오지 못했습니다. 화면을 새로고침한 뒤 다시 눌러 주세요.';

/** 화면에 표가 있으면 그것을, 없으면 지금 주소로 표만 다시 받아 돌려준다. */
export async function findExportTable(): Promise<ExportSource> {
    const onScreen = document.querySelector<HTMLTableElement>('.measurement-table');
    if (onScreen) return { table: onScreen, doc: document };

    const res = await fetch(window.location.pathname + window.location.search, {
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { 'X-FOMS-ERP-SHELL': '1', 'X-FOMS-PC-TABLE': '1' }
    });
    if (!res.ok) throw new Error(LOAD_FAILED);
    const doc = new DOMParser().parseFromString(await res.text(), 'text/html');
    const table = doc.querySelector<HTMLTableElement>('.measurement-table');
    if (!table) throw new Error(LOAD_FAILED);
    const body = table.tBodies[0];
    if (body) apply(body, {});
    return { table: table, doc: doc };
}
