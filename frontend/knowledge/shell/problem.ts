/** 서버가 저장을 거절하며 적은 까닭을 직원이 읽을 글로 바꾼다. */

import type { Display } from '../lib/types';

/** 서버 문제 글 끝(반말) → 해요체 — 차례대로 처음 맞는 것 하나. */
const PROBLEM_ENDS: readonly (readonly [RegExp, string])[] = [[/(어|여)야 한다$/, '$1야 합니다'], [/않는다$/, '않습니다'], [/늦다$/, '늦습니다'], [/크다$/, '큽니다'],
                    [/아니다$/, '아닙니다'], [/이다$/, '입니다'], [/둔다$/, '둡니다'], [/한다$/, '합니다']];
/** 액션 매개변수 칸 이름(서버 액션 표의 이름표와 같다). 값 칸은 display.fields. */
const PARAM_LABELS: Record<string, string> = { key: '지식 코드', base_version: '기준 버전', after: '수정 내용', reason: '사유', to_version: '되돌릴 버전', direct: '바로 반영', ack: '경고를 보고 그대로 저장' };

function own<T>(map: Record<string, T> | null | undefined, name: string): T | null {
  return map && Object.prototype.hasOwnProperty.call(map, name) ? map[name] as T : null;
}

/** 칸 · 고르기 값 · 유형의 코드를 이름으로 바꾼다. 모르는 코드는 그대로 둔다. */
function nameOfCode(code: string, path: string, display: Display): string {
  return own(display.fields, code) || own(PARAM_LABELS, code) || own(own(display.choices, path), code)
    || own(display.types, code)?.label || code;
}

function politeEnd(text: string): string {
  const end = PROBLEM_ENDS.find(([pattern]) => pattern.test(text));
  return end ? text.replace(end[0], end[1]) : text;
}

/** 까닭에 칸 이름이 이미 들어 있는지 본다. 이름이 한 글자면 맨 앞에 있을 때만 친다. */
function isNamed(text: string, label: string): boolean {
  return / — |칸이 /.test(text) || (label.length > 1 ? text.includes(label) : text.startsWith(label));
}

/** 서버 글 하나('칸 자리: 까닭')를 화면 글로 바꾼다. 서버 글은 시험과 옮기기 도구가 칸 자리로 읽으므로 화면에서만 바꾼다. */
function problemText(problem: string, display: Display | null): string {
  const names = display || {};
  const at = problem.indexOf(': ');
  const path = at > 0 ? problem.slice(0, at) : '';
  const reason = (at > 0 ? problem.slice(at + 2) : problem).replace(/\s*\(D[\d\\][^)]*\)/g, '').trim();
  const named = politeEnd(reason
    .replace(/[A-Za-z][A-Za-z0-9_]*(?:\.[a-z0-9_]+)*/g, (code) => nameOfCode(code, path, names)).replace(/ 보다 /g, '보다 '));
  const label = path.startsWith('payload.') ? '' : own(names.fields, path) || own(PARAM_LABELS, path) || '';
  return ((label && !isNamed(named, label) ? label + ': ' : '') + named)
    .replace(/항목/g, '지식').replace(/ — /g, ': ').replace(/꼴이 /g, '형식이 ').replace(/ 칸이 꼭 있어야 합니다$/, ' 입력란은 꼭 채워야 합니다');
}

/** 저장에 실패했을 때 보일 한 줄. 서버가 까닭을 여럿 주면 괄호 안에 잇는다. */
export function problemLine(error: string | null, problems: readonly string[] | null | undefined, display: Display | null): string {
  const list = (problems || []).map((problem) => problemText(String(problem || ''), display));
  return String(error || '') + (list.length ? ' (' + list.join(', ') + ')' : '');
}
