// 옛 화면의 <script> 와 새 main.ts 에 같은 값을 넣고 칸마다 안내 글이 같은지 본다.
import { beforeEach, describe, expect, it, vi } from 'vitest';
import newPage from '../../../templates/account/profile.html?raw';
import oldPage from '../../../templates/auth/profile.html?raw';

const FIELDS = ['current_password', 'new_password', 'confirm_password'] as const;
type Field = (typeof FIELDS)[number];
type Step = [Field, string];

const oldScript = /<script>([\s\S]*?)<\/script>/.exec(oldPage)?.[1] ?? '';

function field(id: Field): HTMLInputElement {
  return document.getElementById(id) as HTMLInputElement;
}

function draw(): void {
  const fields = FIELDS.map((id) => `<input type="password" id="${id}">`).join('');
  document.body.innerHTML = `<form>${fields}<button type="button" data-profile-save></button></form>`;
}

function type(steps: Step[]): string[][] {
  return steps.map(([id, value]) => {
    field(id).value = value;
    field(id).dispatchEvent(new Event('input'));
    return FIELDS.map((name) => field(name).validationMessage);
  });
}

const CASES: Record<string, Step[]> = {
  '현재 비밀번호 없이 새 비밀번호': [['new_password', 'abc'], ['new_password', '']],
  '확인이 어긋났다가 맞음': [['current_password', 'x'], ['new_password', 'abcd'], ['confirm_password', 'abc'], ['confirm_password', 'abcd']],
  '확인을 먼저 적음': [['confirm_password', 'abc'], ['current_password', 'x'], ['new_password', 'abd'], ['new_password', 'abc']],
  '새 비밀번호를 지움': [['current_password', 'x'], ['new_password', 'a'], ['confirm_password', 'b'], ['new_password', ''], ['confirm_password', 'c']],
  '현재 비밀번호를 나중에 적음': [['new_password', 'abc'], ['current_password', 'x'], ['confirm_password', 'abc'], ['new_password', 'abc']],
};

describe('내 정보의 비밀번호 칸 검사', () => {
  beforeEach(() => {
    vi.resetModules();
    draw();
  });

  it.each(Object.entries(CASES))('옛 화면과 같다: %s', async (_name, steps) => {
    new Function(oldScript)();
    const before = type(steps);
    draw();
    await import('../../../frontend/account/main');
    expect(type(steps)).toEqual(before);
    expect(before.flat().some(Boolean)).toBe(true);
  });

  it('파일이 늦게 실리면 그사이 적은 것을 보고 나서야 보내는 단추가 된다', async () => {
    const save = document.querySelector('button') as HTMLButtonElement;
    field('new_password').value = 'abc';
    expect(save.type).toBe('button');
    await import('../../../frontend/account/main');
    expect(field('new_password').validationMessage).toBe('현재 비밀번호를 먼저 입력해주세요.');
    expect(save.type).toBe('submit');
  });

  it('화면에는 보내지 않는 단추로 그려 둔다', () => {
    expect(newPage).toContain('<button type="button" class="btn btn-primary" data-profile-save>정보 저장</button>');
    expect(newPage).not.toContain('type="submit"');
  });
});
