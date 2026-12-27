/** 보낸 안내 기록을 칩 목록으로 바꾼다. 화면은 만지지 않는다. */

export interface Chip {
    kind: 'fail' | 'sms' | 'alim' | 'push';
    label: string;
    meta: string;
    ms: number;
    resent: boolean;
}

export interface SendModel {
    chips: Chip[];
    measurementSent: boolean;
}

/** 주문 문서의 보낸 기록 하나에서 읽는 칸. */
interface SentRecord {
    sent_at?: string | null;
    error?: string | null;
    channel?: string | null;
    kind?: string | null;
    pushed?: unknown;
    stale_drawing_at?: string | null;
    is_modified?: unknown;
}

type SendData = Record<string, unknown>;

interface PushKind {
    key: string;
    label: string;
}

interface KstParts {
    day: string;
    month: number;
    date: number;
    clock: string;
}

// 보내는 업체가 '문자로 대신 보냈다'고 답하는 type 들(발송 이력 창과 같은 값).
const TEXT_CHANNELS = ['SMS', 'LMS', 'MMS'];

// push 종류마다 주문 문서의 이력 키와 칩 이름. 서버 _PUSH_KIND_CONFIG / _ESTIMATE_PUSH_HISTORY_KEY 와 같은 키다.
const PUSH_KINDS: PushKind[] = [
    { key: 'channeltalk_push_drawing', label: '발주 PUSH' },
    { key: 'channeltalk_push', label: '영발 PUSH' },
    { key: 'channeltalk_push_measure_room', label: '실측 PUSH' },
    { key: 'channeltalk_push_as', label: 'AS PUSH' },
    { key: 'channeltalk_push_estimate', label: '견적서 PUSH' },
    { key: 'channeltalk_push_drawing_room', label: '도면방 PUSH' },
];

// 공유 링크 종류. 칩 폭(모바일 두 칸 격자 약 176px)에 들어가도록 짧은 이름을 쓴다.
// 원래 이름(도면·계약서 링크)은 이력 창에 그대로 나온다.
const SHARE_LABELS: Record<string, string> = { drawing: '도면 링크', estimate: '계약서 링크', bundle: '도면+계약 링크' };

/** ISO 문자열을 ms 로 바꾼다. 시간대 표기가 없으면 UTC 로 읽고, 모르면 0 이다. */
function _ms(value: unknown): number {
    if (!value) return 0;
    const raw = String(value);
    const zoned = /(Z|[+-]\d{2}:?\d{2})$/.test(raw) ? raw : raw + 'Z';
    const ms = new Date(zoned).getTime();
    return isNaN(ms) ? 0 : ms;
}

/** 한국 시각의 날짜 조각. */
function _kstParts(ms: number): KstParts {
    const parts = new Intl.DateTimeFormat('ko-KR', {
        timeZone: 'Asia/Seoul',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
    }).formatToParts(new Date(ms));
    const pick = function (type: Intl.DateTimeFormatPartTypes): string {
        const found = parts.find(function (p) { return p.type === type; });
        return found ? found.value : '';
    };
    const hour = pick('hour') === '24' ? '00' : pick('hour');
    return {
        day: pick('year') + '-' + pick('month') + '-' + pick('day'),
        month: parseInt(pick('month'), 10),
        date: parseInt(pick('day'), 10),
        clock: hour + ':' + pick('minute'),
    };
}

/** 칩에 적는 시각. 오늘은 `14:05`, 어제는 `어제 18:30`, 그 전은 `9/21` 이다. nowMs 는 기준 시각(시험에서 고정한다). */
export function shortWhen(ms: number, nowMs: number): string {
    if (!ms) return '';
    const sent = _kstParts(ms);
    if (sent.day === _kstParts(nowMs).day) return sent.clock;
    if (sent.day === _kstParts(nowMs - 24 * 60 * 60 * 1000).day) return '어제 ' + sent.clock;
    return sent.month + '/' + sent.date;
}

function _reasonLabel(code: unknown): string {
    const page = window as Window & { erpAlimtalkReasonLabel?: (code: unknown) => string };
    if (typeof page.erpAlimtalkReasonLabel === 'function') {
        return page.erpAlimtalkReasonLabel(code);
    }
    return String(code || '알 수 없는 오류');
}

function _isText(channel: unknown): boolean {
    return TEXT_CHANNELS.indexOf(String(channel || '').toUpperCase()) !== -1;
}

/** 예약 안내 칩. 보낸 적도 실패한 적도 없으면 null 이다. */
function measureChip(measure: SentRecord | undefined): Chip | null {
    const measurementSent = !!(measure && typeof measure === 'object' && (measure.sent_at || measure.error));
    if (!measurementSent) return null;
    const failed = !!measure.error;
    return {
        kind: failed ? 'fail' : (_isText(measure.channel) ? 'sms' : 'alim'),
        label: failed ? '예약 안내 실패' : '예약 안내',
        meta: failed ? _reasonLabel(measure.error) : '',
        ms: _ms(measure.sent_at),
        resent: false,
    };
}

/** 도면 · 계약서 링크를 보낸 칩. */
function shareChip(share: SentRecord | undefined): Chip | null {
    if (!share || typeof share !== 'object' || (!share.sent_at && !share.error)) return null;
    const failed = !!share.error;
    const name = SHARE_LABELS[share.kind as string] || '링크';
    return {
        kind: failed ? 'fail' : (String(share.channel || '') === 'sms' ? 'sms' : 'alim'),
        label: failed ? name + ' 실패' : name,
        meta: failed ? _reasonLabel(share.error) : '',
        ms: _ms(share.sent_at),
        resent: false,
    };
}

function pushChip(spec: PushKind, record: SentRecord | undefined): Chip | null {
    if (!record || typeof record !== 'object' || (!record.pushed && !record.sent_at)) return null;
    // 발주 PUSH 뒤에 도면을 다시 전달했다는 표시(서버 _mark_order_push_stale). 다시 보내면 사라진다.
    if (record.stale_drawing_at) {
        return { kind: 'fail', label: spec.label + ' · 도면 바뀜', meta: '다시 보내기', ms: _ms(record.stale_drawing_at), resent: false };
    }
    return {
        kind: 'push',
        label: spec.label,
        meta: '',
        ms: _ms(record.sent_at),
        resent: !!record.is_modified,
    };
}

/** 못 보낸 것을 먼저, 그다음은 최근 순으로 놓는다. */
function byFailThenRecent(a: Chip, b: Chip): number {
    const af = a.kind === 'fail' ? 0 : 1;
    const bf = b.kind === 'fail' ? 0 : 1;
    if (af !== bf) return af - bf;
    return b.ms - a.ms;
}

/** 주문 문서에서 칩 목록(정렬을 끝낸 것)과 예약 안내 기록이 있는지를 뽑는다. */
export function buildModel(sd: unknown, nowMs: number): SendModel {
    const data = (sd && typeof sd === 'object' ? sd : {}) as SendData;
    const chips: Chip[] = [];
    const add = function (chip: Chip | null): void {
        if (chip) chips.push(chip);
    };

    const measure = measureChip(data.alimtalk_measurement as SentRecord | undefined);
    const measurementSent = !!measure;
    add(measure);
    add(shareChip(data.alimtalk_share as SentRecord | undefined));
    PUSH_KINDS.forEach(function (spec) {
        add(pushChip(spec, data[spec.key] as SentRecord | undefined));
    });

    chips.forEach(function (chip) {
        if (!chip.meta) chip.meta = shortWhen(chip.ms, nowMs);
    });
    chips.sort(byFailThenRecent);
    return { chips: chips, measurementSent: measurementSent };
}
