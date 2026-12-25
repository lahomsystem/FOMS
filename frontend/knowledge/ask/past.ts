/**
 * 지난 질문 다시 보기 · 모름 답의 [○○팀에 묻기].
 *
 * - 다시 보기: GET /api/brain/chat/questions/<번호> — **다시 묻지 않는다**(모델 · 기록 · 하루 수 없음). 내 질문이거나 그 질문의
 *   팀 묻기 알림을 받은 사람만 서버가 준다(그 밖 404). 받은 값은 물어보기 답 값과 같은 꼴이라 turn.ts 로 그대로 그린다.
 * - 팀에 묻기: POST /api/brain/chat/questions/<번호>/ask-team — 같은 질문은 한 번만(서버가 판정). 보내면 단추가 '전송 완료'.
 * 주소는 '/…/questions/0' 꼴 틀에서 0 을 번호로 바꾼다.
 */

import type { Display } from '../lib/types';
import { clear, getJson, postJson, setStatus, type Reply } from '../shell/dom';
import { icon } from '../shell/icon';
import { answerNode, questionNode } from './turn';
import type { Answer, TeamSent } from './types';
import { askedLine, whenLabel } from './view';

/** '/…/questions/0' 또는 '/…/questions/0/ask-team' 의 0 → 번호. */
export function urlFor(template: string | null, id: string | number | null): string {
  return String(template || '').replace(/\/questions\/0(\/|$)/, '/questions/' + encodeURIComponent(String(id)) + '$1');
}

/** 주소 글의 ?question=<번호>(알림이 여는 질문) — 없거나 꼴이 틀리면 null. */
export function questionFromQuery(search: string | null): string | null {
  const value = new URLSearchParams(String(search || '').replace(/^\?/, '')).get('question') || '';
  return /^\d{1,12}$/.test(value) ? value : null;
}

/** 지난 질문 하나 → {ok, data, error}. */
export function load(template: string | null, id: string | null): Promise<Reply<Answer>> {
  return getJson<Answer>(urlFor(template, id));
}

/** 지난 질문의 물음 · 답 노드 둘 — opts: {display, items, me}. 남의 질문(팀 묻기로 받은 것)은 이름 대신 '팀에 온 질문'. */
export function nodes(data: Answer, opts: { display: Display; items: string | null; me: string }): HTMLElement[] {
  const when = whenLabel(data.asked_at, false) + ' ' + whenLabel(data.asked_at, true);
  const line = data.mine ? askedLine(opts.me, when.trim()) : '팀에 온 질문 · ' + when.trim();
  const qNode = questionNode(data.question, line, []);
  qNode.setAttribute('data-question-of', String(data.id));
  const card = answerNode(data, { display: opts.display, items: opts.items, clock: when.trim(), mine: !!data.mine });
  return [qNode, card];
}

/** [○○팀에 묻기] — 보내면 '전송 완료'(이미 보낸 질문도 같은 모습), 못 보내면 까닭을 카드 알림 줄에. */
export async function sendTeam(template: string | null, card: Element, button: HTMLButtonElement): Promise<void> {
  const line = card.querySelector('[data-feedback-status]');
  button.disabled = true;
  setStatus(line, '보내는 중…');
  const res = await postJson<TeamSent>(urlFor(template, card.getAttribute('data-question')), {});
  if (!res.ok) {
    button.disabled = false;
    setStatus(line, res.error, 'error');
    return;
  }
  clear(button);
  button.appendChild(icon('tick'));
  button.appendChild(document.createTextNode('전송 완료'));
  setStatus(line, res.data.already ? '이미 ' + res.data.team_label + '에 질문했습니다.'
                                   : res.data.team_label + ' ' + res.data.sent + '명에게 알림을 보냈습니다.');
}
