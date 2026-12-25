/** 서버에 묻고 보낸다. 답을 못 받거나 거절당해도 늘 같은 모양으로 돌려준다. */

/** 서버 답. 거절당했으면 `error` 에 직원이 읽을 까닭이 있다. */
export type Answer<T> =
    | { ok: true; data: T; error: null }
    | { ok: false; data: null; error: string };

/** 처리 주소의 앞부분. 뒤에 `<link_id>/<작업>` 이 붙는다. */
export const BASE = '/admin/naver-ingest/';

/** 서버에 보낸다. 위조 요청을 막는 표시는 셸이 `fetch` 에 붙여 준다. */
export function postJson<T = Record<string, unknown>>(url: string, payload?: object | null): Promise<Answer<T>> {
    return request<T>(url, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload || {})
    });
}

/** 서버에 묻기만 한다. 아무것도 바꾸지 않는 요청에 쓴다. */
export function getJson<T = Record<string, unknown>>(url: string): Promise<Answer<T>> {
    return request<T>(url, {
        method: 'GET',
        credentials: 'same-origin',
        headers: { 'Accept': 'application/json' }
    });
}

async function request<T>(url: string, init: RequestInit): Promise<Answer<T>> {
    try {
        const response = await fetch(url, init);
        let data = null;
        try {
            data = await response.json();
        } catch (parseError) {
            data = null;
        }
        if (!data) {
            // 막혔거나 서버가 넘어지면 JSON 이 아닌 글이 온다. 성공으로 넘기지 않는다.
            return { ok: false, data: null, error: '서버 응답을 읽지 못했습니다(HTTP '
                + response.status + '). 새로고침한 뒤 다시 시도하세요.' };
        }
        if (!data.success) {
            return { ok: false, data: null, error: data.error || '요청에 실패했습니다.' };
        }
        return { ok: true, data: data.data, error: null };
    } catch (error) {
        return { ok: false, data: null, error: '요청 중 오류가 발생했습니다: ' + error };
    }
}

/**
 * 단추를 잠그고 보낸다. 잘됐으면 답을 `{ data }` 로 돌려주고 단추는 잠긴 채 둔다.
 * 거절당하면 까닭을 알리고 단추를 다시 연 뒤 null 을 돌려준다.
 */
export async function postFrom<T = Record<string, unknown>>(btn: HTMLButtonElement, url: string,
                                                            payload: object): Promise<{ data: T } | null> {
    btn.disabled = true;
    const result = await postJson<T>(url, payload);
    if (!result.ok) {
        window.alert(result.error);
        btn.disabled = false;
        return null;
    }
    return { data: result.data };
}

/** 어디까지 됐는지 묻는다. 못 받으면 null 이고, 부르는 쪽이 다음 차례에 다시 묻는다. */
export async function readState<T>(url: string): Promise<T | null> {
    try {
        const response = await fetch(url, {
            credentials: 'same-origin',
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        });
        if (!response.ok) {
            return null;
        }
        const body = await response.json();
        return body && body.success ? (body.data || null) : null;
    } catch (error) {
        return null;
    }
}
