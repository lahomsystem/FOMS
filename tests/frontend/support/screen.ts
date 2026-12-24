/** 시험에 쓸 화면을 만들고, 직원이 보고 누르는 일을 대신한다. */

import { onTestFinished } from 'vitest';

const JINJA = /\{#[\s\S]*?#\}|\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\}/g;

/** 템플릿 원문에서 Jinja 태그만 걷어 낸다. 갈래와 반복은 안쪽 내용이 한 번씩 남는다. */
export function plainHtml(template: string): string {
  return template.replace(JINJA, '');
}

/** 화면 틀(body.html)이 제 몸에 적어 두는 값. 탭 코드는 이 값을 보고 켜진다. */
export interface ShellState {
  tab: string;
  /** "시작일..종료일". 비우면 기간을 아직 고르지 않은 화면이다. */
  range?: string;
}

export function setShell(shell: HTMLElement, { tab, range }: Partial<ShellState>): void {
  if (tab !== undefined) shell.setAttribute('data-settlement-active-tab', tab);
  if (range !== undefined) shell.setAttribute('data-settlement-date-range', range);
}

/** 탭 템플릿을 틀에 담아 문서에 붙인다. 시험이 끝나면 다른 화면으로 넘어갈 때처럼 떼어 낸다. */
export function openShell(template: string, state: ShellState): HTMLElement {
  const shell = document.createElement('div');
  shell.setAttribute('data-foms-settlement-dashboard', '1');
  setShell(shell, state);
  shell.innerHTML = plainHtml(template);
  document.body.append(shell);
  onTestFinished(() => {
    shell.remove();
    document.dispatchEvent(new Event('foms:main-content-swapped'));
  });
  return shell;
}

/** 꼭 있어야 하는 자리. 없으면 어느 자리가 없는지 알리며 시험을 멈춘다. */
export function need<T extends HTMLElement = HTMLElement>(root: ParentNode, selector: string): T {
  const node = root.querySelector<T>(selector);
  if (!node) throw new Error(`화면에 ${selector} 자리가 없습니다.`);
  return node;
}

/** 눈에 보이는 글. 이어진 빈칸은 하나로 줄인다. */
export function textOf(root: ParentNode, selector: string): string {
  return (need(root, selector).textContent ?? '').replace(/\s+/g, ' ').trim();
}

export function textsOf(root: ParentNode, selector: string): string[] {
  return Array.from(root.querySelectorAll(selector), (node) => (node.textContent ?? '').replace(/\s+/g, ' ').trim());
}

/** 감추는 클래스는 스스로에게도, 바깥 칸에도 붙을 수 있다. */
export function isShown(root: ParentNode, selector: string): boolean {
  return !need(root, selector).closest('.s-hidden');
}

/** 밀려 있던 답과 화면 갱신이 모두 끝나기를 기다린다. '아무 일도 없었다'를 볼 때도 먼저 부른다. */
export async function settled(): Promise<void> {
  for (let turn = 0; turn < 5; turn += 1) await new Promise((resolve) => { setTimeout(resolve, 0); });
}

export async function press(root: ParentNode, selector: string): Promise<void> {
  need(root, selector).click();
  await settled();
}
