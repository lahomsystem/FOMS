/** 뇌 보기 탭 · 무대의 약속. 옛 파이썬 시험(test_brain3d_assets.py)이 옛 파일의 글자로 보던 것을 동작으로 본다. */
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import { startBrain3d } from '../../../frontend/knowledge/map3d/tab';
import { browser, html, ORBIT_URL, SCENE_URL, server, settle, THREE_URL, type Fake, type Setup } from './map3d-page';

beforeAll(async () => {
  for (const url of [THREE_URL, ORBIT_URL, SCENE_URL]) await import(/* @vite-ignore */ url);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function start(setup: Setup): Promise<{ fake: Fake; asked: string[]; press(type: string): Promise<void> }> {
  const fake = browser(setup, { now: 0 });
  const asked: string[] = [];
  vi.stubGlobal('fetch', server(setup, asked));
  document.body.innerHTML = html(`data-scene-url="${SCENE_URL}"`);
  startBrain3d();
  const press = async (type: string): Promise<void> => {
    document.getElementById('brain-card-brain3d-btn')!.dispatchEvent(new CustomEvent(type));
    await settle(() => document.body.innerHTML + asked.length + fake.log.length);
  };
  return { fake, asked, press };
}

const called = (fake: Fake): unknown[] => fake.log.map((row) => row[0]);

describe('뇌 보기 탭', () => {
  it('탭을 열기 전에는 점도 three 도 받지 않는다', async () => {
    const { fake, asked } = await start({});
    expect(asked).toEqual([]);
    expect(fake.log).toEqual([]);
    expect(document.getElementById('brain-card-brain3d-btn')!.hidden).toBe(false);
  });

  it('WebGL 은 성능이 크게 모자라면 열지 않게 만들고, 탭을 닫으면 고리와 문맥을 놓는다', async () => {
    const { fake, press } = await start({});
    await press('shown.bs.tab');
    expect(fake.log[0]).toEqual(['renderer', expect.objectContaining({ failIfMajorPerformanceCaveat: true })]);
    fake.log.length = 0;
    await press('hidden.bs.tab');
    expect(called(fake)).toEqual(['loop', 'dispose', 'lose']);
    expect(fake.loop).toBeNull();
    expect(document.querySelector('[data-brain3d-canvas]')!.children.length).toBe(0);
  });

  it('손으로 돌리기 시작하면 저절로 도는 것이 멈춘다', async () => {
    interface Controls { autoRotate: boolean; dispatchEvent(event: { type: string }): void }
    const { OrbitControls } = await import(/* @vite-ignore */ ORBIT_URL) as { OrbitControls: { prototype: { addEventListener(): void } } };
    const listening = vi.spyOn(OrbitControls.prototype, 'addEventListener');
    const { press } = await start({});
    await press('shown.bs.tab');
    const controls = listening.mock.contexts[0] as unknown as Controls;
    expect(controls.autoRotate).toBe(true);
    controls.dispatchEvent({ type: 'start' });
    expect(controls.autoRotate).toBe(false);
  });

  it('소프트웨어 그리기면 탭을 숨긴 채 둔다', async () => {
    await start({ probeName: 'ANGLE (SwiftShader)' });
    expect(document.getElementById('brain-card-brain3d-btn')!.hidden).toBe(true);
    expect(document.querySelector('[data-brain3d]')!.getAttribute('data-brain3d-verdict')).toBe('software');
  });
});
