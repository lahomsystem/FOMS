/** three.js 가운데 뇌 보기가 쓰는 만큼의 모양. 꾸러미가 없어 화면에서 주소로 받아 온다. */

export interface Disposable {
  dispose(): void;
}

export interface Vector2 {
  x: number;
  y: number;
}

export interface Color {
  r: number;
  g: number;
  b: number;
}

export interface Matrix4 {
  makeTranslation(x: number, y: number, z: number): unknown;
}

export interface BufferAttribute {
  array: Float32Array;
  count: number;
  needsUpdate: boolean;
  getX(i: number): number;
  getY(i: number): number;
  getZ(i: number): number;
  setX(i: number, x: number): unknown;
  setXYZ(i: number, x: number, y: number, z: number): unknown;
}

export interface Attributes {
  position: BufferAttribute;
  normal: BufferAttribute;
}

export interface BufferGeometry extends Disposable {
  attributes: Attributes;
  setAttribute(name: string, attribute: BufferAttribute): unknown;
  setIndex(index: BufferAttribute): unknown;
  computeVertexNormals(): void;
  rotateX(angle: number): unknown;
  translate(x: number, y: number, z: number): unknown;
}

export interface Object3D {
  renderOrder: number;
  frustumCulled: boolean;
}

export interface Group extends Object3D {
  add(...objects: Object3D[]): unknown;
}

export interface Vector3 {
  x: number;
  y: number;
  z: number;
  set(x: number, y: number, z: number): Vector3;
  project(camera: Camera): Vector3;
}

export interface Camera {
  position: Vector3;
  aspect: number;
  updateProjectionMatrix(): void;
}

export interface Context {
  getExtension(name: string): { UNMASKED_RENDERER_WEBGL: number } | null;
  getParameter(name: number): unknown;
  RENDERER: number;
}

export interface RendererParams {
  antialias: boolean;
  alpha: boolean;
  powerPreference: string;
  failIfMajorPerformanceCaveat: boolean;
}

export interface Renderer extends Disposable {
  domElement: HTMLCanvasElement;
  setPixelRatio(ratio: number): void;
  setClearColor(color: number, alpha: number): void;
  setSize(width: number, height: number, updateStyle: boolean): void;
  setAnimationLoop(loop: (() => void) | null): unknown;
  render(scene: Scene, camera: Camera): void;
  getContext(): Context;
  forceContextLoss(): void;
}

export interface Controls extends Disposable {
  target: Vector3;
  enableDamping: boolean;
  minDistance: number;
  maxDistance: number;
  autoRotate: boolean;
  autoRotateSpeed: number;
  update(): boolean;
  addEventListener(type: 'change' | 'start', listener: () => void): void;
}

/** 화면에서 `import()` 로 받은 OrbitControls 생성자. */
export type OrbitControlsMaker = new (camera: Camera, element: HTMLElement) => Controls;

export interface Scene {
  add(...objects: Object3D[]): unknown;
  remove(...objects: Object3D[]): unknown;
}

export interface Drawn extends Object3D {
  geometry: BufferGeometry;
}

export interface InstancedMesh extends Object3D, Disposable {
  count: number;
  setMatrixAt(i: number, matrix: Matrix4): void;
}

/** U 는 만들 때 넘긴 uniforms 의 모양. */
export interface ShaderMaterial<U> extends Disposable {
  uniforms: U;
}

export interface ShaderParams<U> {
  vertexShader: string;
  fragmentShader: string;
  uniforms: U;
  transparent?: boolean;
  depthWrite?: boolean;
  depthTest?: boolean;
  depthFunc?: number;
  blending?: number;
}

/** 화면에서 `import()` 로 받은 three 모듈. */
export interface Three {
  LessEqualDepth: number;
  AdditiveBlending: number;
  WebGLRenderer: new (params: RendererParams) => Renderer;
  PerspectiveCamera: new (fov: number, aspect: number, near: number, far: number) => Camera;
  Scene: new () => Scene;
  Vector3: new () => Vector3;
  Vector2: new (x: number, y: number) => Vector2;
  Color: new (color: string) => Color;
  Matrix4: new () => Matrix4;
  BufferGeometry: new () => BufferGeometry;
  BufferAttribute: new (array: Float32Array | Uint32Array, itemSize: number) => BufferAttribute;
  InstancedBufferAttribute: new (array: Float32Array, itemSize: number) => BufferAttribute;
  PlaneGeometry: new (width: number, height: number) => BufferGeometry;
  LatheGeometry: new (points: Vector2[], segments: number) => BufferGeometry;
  Group: new () => Group;
  Mesh: new (geometry: BufferGeometry, material: Disposable) => Object3D;
  InstancedMesh: new (geometry: BufferGeometry, material: Disposable, count: number) => InstancedMesh;
  LineSegments: new (geometry: BufferGeometry, material: Disposable) => Drawn;
  Points: new (geometry: BufferGeometry, material: Disposable) => Drawn;
  MeshBasicMaterial: new (params: { colorWrite: boolean; depthWrite: boolean }) => Disposable;
  LineBasicMaterial: new (params: {
    vertexColors: boolean; transparent: boolean; opacity: number; depthWrite: boolean; depthTest: boolean; blending: number;
  }) => Disposable;
  ShaderMaterial: new <U>(params: ShaderParams<U>) => ShaderMaterial<U>;
}
