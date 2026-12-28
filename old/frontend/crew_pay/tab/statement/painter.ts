/** 명세서 그림을 그리는 붓. 글 · 상자 · 줄 · 알약을 그린다. */

export const COLORS = {
  brand: '#3a4490', back: '#f3f5f9', card: '#ffffff', line: '#dde1e6', strongLine: '#c1c7d0', rowLine: '#e8ebf0',
  text: '#14171c', softText: '#4b525d', onBrand: '#ffffff', warnText: '#7a4100',
} as const;

const CHIP_COLORS = {
  ok: { fill: '#d9f2e3', text: '#14532d', line: '#8fd1a9' },
  warn: { fill: '#ffe9c2', text: COLORS.warnText, line: '#f0b865' },
} as const;

/** 글의 크기 · 굵기 · 색. 오른쪽에 맞추면 `x` 가 글의 끝이다. */
export interface TextLook {
  size: number;
  weight: number;
  color: string;
  isRight?: boolean;
}

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
  radius: number;
}

export type Painter = ReturnType<typeof painterOn>;

export function painterOn(canvas: CanvasRenderingContext2D, family: string) {
  const useFont = ({ size, weight }: Pick<TextLook, 'size' | 'weight'>): void => { canvas.font = `${weight} ${size}px ${family}`; };

  function width(text: string, look: Pick<TextLook, 'size' | 'weight'>): number {
    useFont(look);
    return canvas.measureText(text).width;
  }

  /** `y` 는 글의 가운데다. 글의 너비를 돌려준다. */
  function text(words: string, x: number, y: number, look: TextLook): number {
    useFont(look);
    canvas.fillStyle = look.color;
    canvas.textAlign = look.isRight ? 'right' : 'left';
    canvas.textBaseline = 'middle';
    canvas.fillText(words, x, y);
    return canvas.measureText(words).width;
  }

  /** 너비를 넘으면 줄을 나눈다. 띄어 쓴 곳에서 먼저 끊고, 없으면 글자 사이에서 끊는다. */
  function wrap(words: string, maxWidth: number, look: Pick<TextLook, 'size' | 'weight'>): string[] {
    useFont(look);
    const lines: string[] = [];
    let line = '';
    for (const letter of words.split('')) {
      if (line && canvas.measureText(line + letter).width > maxWidth) {
        const space = line.lastIndexOf(' ');
        lines.push(space > 0 ? line.slice(0, space) : line);
        line = space > 0 ? line.slice(space + 1) : '';
      }
      line += letter;
    }
    if (line || !lines.length) lines.push(line);
    return lines;
  }

  function box({ x, y, width: wide, height, radius }: Box, fill: string, line: string): void {
    const right = x + wide;
    const bottom = y + height;
    canvas.beginPath();
    canvas.moveTo(x + radius, y);
    canvas.arcTo(right, y, right, bottom, radius);
    canvas.arcTo(right, bottom, x, bottom, radius);
    canvas.arcTo(x, bottom, x, y, radius);
    canvas.arcTo(x, y, right, y, radius);
    canvas.closePath();
    canvas.fillStyle = fill;
    canvas.fill();
    canvas.strokeStyle = line;
    canvas.lineWidth = 1;
    canvas.stroke();
  }

  function rect(x: number, y: number, wide: number, height: number, color: string): void {
    canvas.fillStyle = color;
    canvas.fillRect(x, y, wide, height);
  }

  /** `middle` 은 알약의 가운데 높이다. 알약의 너비를 돌려준다. */
  function chip(words: string, x: number, middle: number, tone: keyof typeof CHIP_COLORS, isRight = false): number {
    const colors = CHIP_COLORS[tone];
    const look = { size: 14, weight: 700, color: colors.text };
    const wide = width(words, look) + 16;
    const left = isRight ? x - wide : x;
    box({ x: left + 0.5, y: middle - 11.5, width: wide - 1, height: 23, radius: 6 }, colors.fill, colors.line);
    text(words, left + 8, middle + 0.5, look);
    return wide;
  }

  /** 그리는 동안만 흐리게 한다. */
  function faded(alpha: number, paint: () => void): void {
    canvas.globalAlpha = alpha;
    paint();
    canvas.globalAlpha = 1;
  }

  return { width, text, wrap, box, rect, chip, faded };
}
