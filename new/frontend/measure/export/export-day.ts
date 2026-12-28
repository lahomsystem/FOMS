/** 그림에 적을 실측 날짜를 고르고 글자로 바꾼다. */

/** 어느 화면에서 저장하나: PC 표 또는 휴대폰 목록. */
export type ExportMode = 'pc' | 'glance';
/** 파일 이름에 쓸 날짜와 그림 제목. */
export type ExportDate = { labelYyMmDd: string; titleText: string };

function localDateIso(): string {
    const d = new Date();
    return [
        d.getFullYear(),
        String(d.getMonth() + 1).padStart(2, '0'),
        String(d.getDate()).padStart(2, '0')
    ].join('-');
}

/** YYYY-MM-DD 를 YY-MM-DD 로 바꾼다. 날짜 꼴이 아니면 오늘이다. */
function toYyMmDd(isoDateStr: string): string {
    const parts = String(isoDateStr || '').trim().split('-');
    if (parts.length !== 3) {
        return toYyMmDd(localDateIso());
    }
    const yy = String(parts[0]).slice(-2);
    return yy + '-' + parts[1] + '-' + parts[2];
}

/** YYYY-MM-DD 를 'YYYY년 M월 D일' 로 바꾼다. 날짜 꼴이 아니면 오늘이다. */
function toKoreanDateLabel(isoDateStr: string): string {
    const parts = String(isoDateStr || '').trim().split('-');
    if (parts.length !== 3) {
        return toKoreanDateLabel(localDateIso());
    }
    return Number(parts[0]) + '년 ' + Number(parts[1]) + '월 ' + Number(parts[2]) + '일';
}

/**
 * 표 제목·파일명 날짜.
 * - PC: 첫 input[name="date"] 값, 없으면 오늘(기존 규칙 그대로).
 * - 모바일 글랜스: 서버가 표를 그린 날짜(section[data-meas-glance-date]). 필터 서랍에서 바꾸고
 *   아직 적용하지 않은 입력값(.value)을 읽으면 제목·파일명이 표의 행과 어긋난다. 비어 있으면
 *   입력의 서버 렌더 값(defaultValue), 그것도 없으면 오늘.
 */
export function resolveExportDate(mode: ExportMode, doc: Document): ExportDate {
    const dateInput = doc.querySelector<HTMLInputElement>('input[name="date"]');
    let dateStr;
    if (mode === 'glance') {
        const panel = document.querySelector('[data-meas-glance]');
        const panelDate = panel ? panel.getAttribute('data-meas-glance-date') : '';
        dateStr = panelDate || (dateInput ? dateInput.defaultValue : '') || localDateIso();
    } else {
        dateStr = dateInput ? dateInput.value : localDateIso();
    }
    return {
        labelYyMmDd: toYyMmDd(dateStr),
        titleText: toKoreanDateLabel(dateStr) + ' 실측 일정'
    };
}
