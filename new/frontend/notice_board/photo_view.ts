/** 크게 띄운 사진의 배율과 자리를 셈해 화면에 그린다. */
export interface Point {
  x: number;
  y: number;
}

const MAX = 4;

/** 직원이 정한 화면 크기 배율. 사진 창이 떠 있는 동안에도 바뀔 수 있어 쓸 때마다 읽는다. */
function uiZoom(): number {
  const { fomsUiZoom } = window as Window & { fomsUiZoom?: () => number };
  return fomsUiZoom ? fomsUiZoom() : 1;
}

export function limitScale(scale: number): number {
  return Math.min(MAX, Math.max(1, scale));
}

/** 사진의 배율과 옮긴 자리. 옮긴 자리는 화면에 보이는 크기로 잰다. */
export class PhotoView {
  scale = 1;
  tx = 0;
  ty = 0;

  constructor(readonly stage: HTMLElement, readonly img: HTMLElement) {}

  isZoomed(): boolean {
    return this.scale > 1.01;
  }

  paint(): void {
    const zoom = uiZoom();
    this.img.style.transform = this.isZoomed()
      ? `translate(${this.tx / zoom}px,${this.ty / zoom}px) scale(${this.scale})`
      : '';
    this.img.classList.toggle('is-zoomed', this.isZoomed());
  }

  moveTo(tx: number, ty: number): void {
    this.tx = tx;
    this.ty = ty;
  }

  /** 사진이 무대 밖으로 다 나가지 않게 묶고 그린다. */
  paintInside(): void {
    const box = this.stage.getBoundingClientRect();
    const zoom = uiZoom(); // offsetWidth 는 배율을 곱하기 전 크기이고 box 는 보이는 크기다
    const mx = Math.max(0, (this.img.offsetWidth * zoom * this.scale - box.width) / 2);
    const my = Math.max(0, (this.img.offsetHeight * zoom * this.scale - box.height) / 2);
    this.moveTo(Math.min(mx, Math.max(-mx, this.tx)), Math.min(my, Math.max(-my, this.ty)));
    this.paint();
  }

  reset(): void {
    this.scale = 1;
    this.moveTo(0, 0);
    this.paint();
  }

  /** 손짓이 끝나면 화면 끝에 맞추고, 1배까지 줄였으면 처음으로 돌린다. */
  settle(): void {
    if (this.isZoomed()) this.paintInside();
    else this.reset();
  }

  /** 무대 가운데에서 잰 자리. */
  fromCenter({ x, y }: Point): Point {
    const box = this.stage.getBoundingClientRect();
    return { x: x - (box.left + box.width / 2), y: y - (box.top + box.height / 2) };
  }

  /** 화면의 한 점이 손가락이나 마우스 밑에 그대로 남게 확대한다. */
  zoomAt(wanted: number, cx: number, cy: number): void {
    const next = limitScale(wanted);
    if (next <= 1.01) { this.reset(); return; }
    const at = this.fromCenter({ x: cx, y: cy });
    const ratio = next / this.scale;
    this.moveTo(at.x - ratio * (at.x - this.tx), at.y - ratio * (at.y - this.ty));
    this.scale = next;
    this.paintInside();
  }
}
