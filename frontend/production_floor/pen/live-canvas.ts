/** 쓰는 동안 선을 그리는 캔버스. 도면 위 맨 끝에 한 장 놓고, 펜을 떼면 비쳐 보이게 숨긴다. */

export type Paper = CanvasRenderingContext2D;

export interface Sheet {
  canvas: HTMLCanvasElement;
  paper: Paper;
}

const STYLE: Partial<CSSStyleDeclaration> & { webkitTouchCallout: string } = {
  position: 'absolute', left: '0', top: '0', width: '100%', height: '100%', opacity: '0', touchAction: 'none', webkitTouchCallout: 'none', userSelect: 'none',
};

/** 크기를 바꾸면 그림이 지워지므로 다를 때만 바꾼다. */
function resize(canvas: HTMLCanvasElement, width: number, height: number): void {
  if (canvas.width === width && canvas.height === height) return;
  canvas.width = width;
  canvas.height = height;
}

/** 저지연 캔버스는 어떤 태블릿에서 까맣게 나오므로 보통 캔버스를 쓴다. */
function sheetOf(canvas: HTMLCanvasElement): Sheet | null {
  const paper = canvas.getContext('2d');
  return paper && { canvas, paper };
}

export class LiveCanvas {
  canvas: HTMLCanvasElement | null = null;
  front: Sheet | null = null;
  /** 예측 점을 지울 때 되살릴 진짜 선. 예측 점이 오는 기기에서만 만든다. */
  spare: Sheet | null = null;

  constructor(private readonly stage: HTMLElement) {}

  /** 늘 맨 위에 둔다. 판을 열 때 크기까지 잡아 두어 펜이 닿는 순간에 늦지 않게 한다. */
  place(): HTMLCanvasElement {
    if (this.canvas) {
      if (this.canvas.parentNode !== this.stage || this.canvas.nextSibling) this.stage.appendChild(this.canvas);
      return this.canvas;
    }
    const canvas = document.createElement('canvas');
    canvas.setAttribute('data-pp-live', '');
    canvas.setAttribute('aria-hidden', 'true');
    this.stage.appendChild(canvas);
    Object.assign(canvas.style, STYLE);
    this.canvas = canvas;
    this.front = sheetOf(canvas);
    this.fit(canvas);
    return canvas;
  }

  /** 기기 배율을 곱한 크기로 맞춰 또렷하게 그린다. 화면에 보이는 자리를 돌려준다. */
  fit(canvas: HTMLCanvasElement): DOMRect {
    const box = canvas.getBoundingClientRect();
    const ratio = window.devicePixelRatio || 1;
    resize(canvas, Math.max(1, Math.round(box.width * ratio)), Math.max(1, Math.round(box.height * ratio)));
    if (this.spare) resize(this.spare.canvas, canvas.width, canvas.height);
    return box;
  }

  makeSpare(): void {
    if (this.spare || !this.canvas) return;
    this.spare = sheetOf(document.createElement('canvas'));
    this.fit(this.canvas);
  }

  show(opacity: string): void {
    if (this.canvas) this.canvas.style.opacity = opacity;
  }

  remove(): void {
    this.canvas?.remove();
    this.canvas = this.front = this.spare = null;
  }
}
