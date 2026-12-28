/** 관리자 홈의 채널톡 지표 카드. */

interface ChannelHealth {
  readiness?: string;
  flag_violations?: string[];
  metrics?: {
    delivery_success_rate?: number | null;
    duplicate_rate?: number | null;
    parse_success_rate?: number | null;
  } | null;
  queue?: { backlog_count?: number };
}

interface HealthAnswer {
  success?: boolean;
  error?: string;
  message?: string;
}

/** 카드에 지표를 채우고, 새로고침 단추를 누르면 다시 채운다. */
export function startChannelStats(card: HTMLElement): void {
  const load = (): Promise<void> => showStats(card);
  card.querySelector('[data-channel-refresh]')?.addEventListener('click', load);
  void load();
}

async function showStats(card: HTMLElement): Promise<void> {
  try {
    const health = await readHealth();
    const metrics = health.metrics ?? {};
    write(card, '[data-channel-push]', withUnit(metrics.delivery_success_rate, '%'));
    write(card, '[data-channel-duplicate]', withUnit(metrics.duplicate_rate, '%'));
    write(card, '[data-channel-parse]', withUnit(metrics.parse_success_rate, '%'));
    write(card, '[data-channel-backlog]', withUnit(health.queue?.backlog_count, '건'));
    showAlerts(card, alertsFor(health));
  } catch (error) {
    console.error('Error fetching channel stats:', error);
    const reason = error instanceof Error ? error.message : String(error);
    showAlerts(card, [`상태를 불러올 수 없습니다. (${reason})`]);
  }
}

/** 연동이 고장 나면 서버는 503 과 함께 지표를 준다. 그래서 503 은 오류로 보지 않는다. */
async function readHealth(): Promise<ChannelHealth> {
  const response = await fetch('/api/channel/health');
  const answer = parseAnswer(await response.text(), response.ok);
  if (!response.ok && response.status !== 503) {
    throw new Error(answer?.error || answer?.message || 'Network response was not ok');
  }
  if (!answer) throw new Error('Empty response');
  return answer;
}

/** JSON 이 아닌 오류 글이 오면 그 글을 그대로 알린다. */
function parseAnswer(text: string, ok: boolean): (ChannelHealth & HealthAnswer) | null {
  if (!text) return null;
  try {
    return JSON.parse(text) as ChannelHealth & HealthAnswer;
  } catch (error) {
    throw ok ? error : new Error(text);
  }
}

/** 지표가 아예 없으면 알리지 않고, 값이 `null` 이면 0 으로 본다. */
function alertsFor({ metrics, readiness, flag_violations: broken }: ChannelHealth): string[] {
  const alerts: string[] = [];
  if (Number(metrics?.delivery_success_rate) < 95) {
    alerts.push('⚠️ Push 성공률이 95% 미만입니다.');
  }
  if (Number(metrics?.duplicate_rate) > 2) alerts.push('⚠️ 중복 비율이 2%를 초과했습니다.');
  if (Number(metrics?.parse_success_rate) < 90) alerts.push('⚠️ 파싱 성공률이 낮습니다.');
  if (readiness === 'fail') {
    alerts.push(
      broken?.length
        ? `⚠️ 시스템 상태가 fail입니다: ${broken.join(', ')}`
        : '⚠️ 채널톡 연동 환경변수 또는 Worker가 정상 설정되지 않았습니다 (readiness: fail).',
    );
  }
  return alerts;
}

function withUnit(value: number | null | undefined, unit: string): string {
  return value === undefined ? '-' : `${value}${unit}`;
}

function write(card: HTMLElement, selector: string, text: string): void {
  const place = card.querySelector(selector);
  if (place) place.textContent = text;
}

function showAlerts(card: HTMLElement, alerts: string[]): void {
  write(card, '[data-channel-alerts]', '');
  const place = card.querySelector('[data-channel-alerts]');
  alerts.forEach((text, index) => {
    if (index) place?.append(document.createElement('br'));
    place?.append(text);
  });
}
