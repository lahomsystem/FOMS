/**
 * 그림판 라이브러리 Konva 의 타입. `static/vendor/konva.min.js` 가 전역 `Konva` 를 만든다.
 * 마법사가 쓰는 것만 적는다. 새로 쓰는 것이 생기면 여기에 더한다.
 */
declare namespace Konva {
  type Point = import('./types').Point;
  interface ClientRect extends Point { width: number; height: number }

  /** 값을 읽고 쓰는 함수. 쓸 때는 노드를 돌려준다. */
  interface Value<T> { (): T; (value: T): unknown }

  /** 그림판에서 난 일. `evt` 는 브라우저가 준 것이라, 코드로 부른 일에는 없을 수 있다. */
  interface KonvaEvent<E = MouseEvent | TouchEvent | PointerEvent> {
    target: Node;
    currentTarget: Node;
    evt: E;
    cancelBubble: boolean;
  }

  /** 노드에 달아 두는 마법사의 값. */
  interface NodeNotes {
    annoType: import('./types').ObjectType;
    /** 시트의 것과 잇는 id. */
    objId: string;
    annoLocked: boolean;
    /** 모양이 여럿인 글을 그려 보고 잰 폭. */
    richWidth: number;
    /** Shift 로 한 방향만 끌 때의 처음 자리와 방향. */
    dragStartAbs: Point | null;
    dragAxis: 'x' | 'y' | null;
  }

  interface NodeConfig {
    x?: number; y?: number; width?: number; height?: number;
    rotation?: number;
    scaleX?: number; scaleY?: number;
    opacity?: number;
    name?: string;
    draggable?: boolean;
    listening?: boolean;
  }

  interface ShapeConfig extends NodeConfig {
    fill?: string;
    stroke?: string;
    strokeWidth?: number;
    strokeScaleEnabled?: boolean;
    hitStrokeWidth?: number | 'auto';
    dash?: number[];
    lineCap?: 'butt' | 'round' | 'square';
    lineJoin?: 'miter' | 'round' | 'bevel';
    sceneFunc?: (context: Context, shape: Shape) => void;
  }

  interface TextConfig extends ShapeConfig {
    text?: string;
    fontSize?: number;
    fontFamily?: string;
    fontStyle?: string;
    align?: string;
    lineHeight?: number;
    wrap?: 'word' | 'char' | 'none';
  }

  interface ImageConfig extends ShapeConfig { image?: CanvasImageSource }
  interface EllipseConfig extends ShapeConfig { radiusX: number; radiusY: number }
  interface LineConfig extends ShapeConfig { points?: number[]; tension?: number }
  interface ArrowConfig extends LineConfig { pointerLength?: number; pointerWidth?: number }

  interface TransformerConfig extends NodeConfig {
    nodes?: Node[];
    rotateEnabled?: boolean;
    keepRatio?: boolean;
    flipEnabled?: boolean;
    enabledAnchors?: string[];
    anchorSize?: number;
    anchorStroke?: string;
    anchorFill?: string;
    borderStroke?: string;
    borderStrokeWidth?: number;
    rotateAnchorOffset?: number;
    rotationSnaps?: number[];
    rotationSnapTolerance?: number;
    shiftBehavior?: 'default' | 'inverted' | 'none';
    ignoreStroke?: boolean;
  }

  interface StageConfig extends NodeConfig { container: HTMLElement | string }

  /** 그릴 때 받는 붓. `_context` 는 브라우저의 진짜 붓이다. */
  interface Context { readonly _context: CanvasRenderingContext2D }
  interface Canvas { getPixelRatio(): number; setPixelRatio(ratio: number): void }
  interface Transform { point(at: Point): Point }

  class Node {
    readonly attrs: Record<string, unknown>;
    readonly x: Value<number>;
    readonly y: Value<number>;
    readonly width: Value<number>;
    readonly height: Value<number>;
    readonly scaleX: Value<number>;
    readonly scaleY: Value<number>;
    readonly scale: Value<Point>;
    readonly rotation: Value<number>;
    readonly opacity: Value<number>;
    readonly position: Value<Point>;
    readonly absolutePosition: Value<Point>;
    readonly zIndex: Value<number>;
    readonly name: Value<string>;
    readonly draggable: Value<boolean>;
    readonly globalCompositeOperation: Value<GlobalCompositeOperation>;
    dragBoundFunc(bound: (at: Point) => Point): this;
    hasName(name: string): boolean;
    getAttr<K extends keyof NodeNotes>(name: K): NodeNotes[K] | undefined;
    setAttr<K extends keyof NodeNotes>(name: K, value: NodeNotes[K]): this;
    setAttrs(config: ShapeConfig & { radiusX?: number; radiusY?: number }): this;
    getClassName(): string;
    getParent(): Container | null;
    getLayer(): Layer | null;
    getStage(): Stage | null;
    getAbsoluteTransform(): Transform;
    getClientRect(options?: { skipStroke?: boolean; skipShadow?: boolean }): ClientRect;
    toCanvas(options?: { pixelRatio?: number }): HTMLCanvasElement;
    on(names: string, listener: (event: KonvaEvent) => void): this;
    stopDrag(): void;
    hide(): this;
    moveToTop(): boolean;
    destroy(): this;
  }

  class Container<Child extends Node = Node> extends Node {
    add(...children: Child[]): this;
    /** 이름은 '.이름', 종류는 '종류' 로 찾는다. */
    find<T extends Node = Node>(selector: string): T[];
    findOne<T extends Node = Node>(selector: string): T | undefined;
  }

  class Stage extends Container<Layer> {
    constructor(config: StageConfig);
    readonly bufferCanvas?: Canvas;
    /** 그림판을 넣은 요소. */
    container(): HTMLElement;
    getLayers(): Layer[];
    getIntersection(at: Point): Shape | null;
  }

  class Layer extends Container {
    constructor(config?: NodeConfig);
    getCanvas(): Canvas;
    draw(): this;
    batchDraw(): this;
  }

  class Group extends Container { constructor(config?: NodeConfig) }

  class Shape extends Node {
    readonly fill: Value<string>;
    readonly stroke: Value<string>;
    readonly strokeWidth: Value<number>;
    readonly sceneFunc: Value<((context: Context, shape: Shape) => void) | undefined>;
    /** 종류마다 정해진 그리기. */
    _sceneFunc(context: Context): void;
  }

  class Rect extends Shape { constructor(config?: ShapeConfig) }

  class Ellipse extends Shape {
    constructor(config: EllipseConfig);
    readonly radiusX: Value<number>;
    readonly radiusY: Value<number>;
  }

  class Line extends Shape {
    constructor(config?: LineConfig);
    readonly points: Value<number[]>;
  }

  class Arrow extends Line { constructor(config?: ArrowConfig) }

  class Text extends Shape {
    constructor(config?: TextConfig);
  }

  class Image extends Shape {
    constructor(config: ImageConfig);
    readonly image: Value<CanvasImageSource | undefined>;
  }

  class Transformer extends Group {
    constructor(config?: TransformerConfig);
    readonly nodes: Value<Node[]>;
    readonly keepRatio: Value<boolean>;
    readonly rotateEnabled: Value<boolean>;
    readonly enabledAnchors: Value<string[]>;
    readonly rotationSnaps: Value<number[]>;
    readonly rotationSnapTolerance: Value<number>;
    readonly shouldOverdrawWholeArea: Value<boolean>;
    forceUpdate(): void;
  }
}
