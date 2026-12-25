/** 진짜 three 에 renderer 만 가짜로 끼운 것. WebGL 없이 무대를 돌려 부른 것을 적는다. */
export * from '../../../static/vendor/three-0.187.0/three.module.js';

const round = (value) => Math.round(value * 1000) / 1000;
const sum = (array) => round(Array.from(array).reduce((a, b) => a + b, 0));

/** 장면에 올라간 것들을 수 몇 개로 줄인다. */
function digest(scene, camera) {
  const things = [];
  scene.traverse((thing) => {
    const attrs = thing.geometry ? thing.geometry.attributes : {};
    things.push([thing.type, thing.count ?? null, thing.instanceMatrix ? sum(thing.instanceMatrix.array) : null,
      Object.keys(attrs).sort().map((name) => name + '=' + sum(attrs[name].array)).join(' '),
      thing.material && thing.material.uniforms && thing.material.uniforms.uOpacity
        ? thing.material.uniforms.uOpacity.value : null]);
  });
  return { things, camera: [round(camera.position.x), round(camera.position.y), round(camera.position.z), camera.aspect] };
}

export class WebGLRenderer {
  constructor(params) {
    const fake = globalThis.brain3dFake;
    fake.log.push(['renderer', params]);
    if (fake.broken) throw new Error('WebGL 을 열 수 없다');
    this.domElement = document.createElement('canvas');
  }

  setPixelRatio(ratio) { globalThis.brain3dFake.log.push(['ratio', ratio]); }

  setClearColor(color, alpha) { globalThis.brain3dFake.log.push(['clear', color, alpha]); }

  setSize(w, h, style) { globalThis.brain3dFake.log.push(['size', w, h, style]); }

  setAnimationLoop(loop) {
    globalThis.brain3dFake.loop = loop;
    globalThis.brain3dFake.log.push(['loop', !!loop]);
  }

  render(scene, camera) { globalThis.brain3dFake.log.push(['render', digest(scene, camera)]); }

  getContext() {
    return { RENDERER: 1, getExtension: () => null, getParameter: () => globalThis.brain3dFake.stageName };
  }

  dispose() { globalThis.brain3dFake.log.push(['dispose']); }

  forceContextLoss() { globalThis.brain3dFake.log.push(['lose']); }
}
