/** 서버에 묻고 보낸다. 답을 못 받거나 거절당해도 늘 같은 모양으로 돌려준다. */

/** mutation 라우트 접두어. 뒤에 `<link_id>/<작업>` 이 붙는다. */
export const BASE = '/admin/naver-ingest/';

/**
 * JSON POST 한 번. 프로젝트 규칙대로 try/catch + `data.success` 검증을 여기 모은다.
 * CSRF 헤더는 공용 fetch 래퍼가 붙인다.
 */
export async function postJson(url, payload) {
    try {
        const response = await fetch(url, {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload || {})
        });
        let data = null;
        try {
            data = await response.json();
        } catch (parseError) {
            data = null;
        }
        if (!data) {
            // 403/500 이 HTML 로 오는 경우다 — 조용히 성공으로 넘기지 않는다.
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
 * JSON GET 한 번 — `postJson` 의 거울(같은 `{ok, data, error}` 모양, try/catch +
 * `data.success` 검증). 서버가 계산만 하고 아무것도 바꾸지 않는 요청(클레임 미리보기)에 쓴다.
 */
export async function getJson(url) {
    try {
        const response = await fetch(url, {
            method: 'GET',
            credentials: 'same-origin',
            headers: { 'Accept': 'application/json' }
        });
        let data = null;
        try {
            data = await response.json();
        } catch (parseError) {
            data = null;
        }
        if (!data) {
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
