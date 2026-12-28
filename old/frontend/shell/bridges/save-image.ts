/** 화면에서 만든 그림을 PNG 파일로 저장한다(save-image.js). 기기마다 받는 길이 달라 그 스크립트에 맡긴다. */

interface ImageSaver {
  fromCanvas(canvas: HTMLCanvasElement, filename: string): Promise<void>;
  fromBlob(blob: Blob, filename: string): Promise<void>;
}

type WithSaver = Window & { FomsSaveImage?: ImageSaver };

/** 저장했으면 true, 스크립트가 이 화면에 없으면 false. 저장하지 못하면 화면에 그대로 보일 까닭을 담아 던진다. */
export async function saveImage(image: HTMLCanvasElement | Blob, filename: string): Promise<boolean> {
  const saver = (window as WithSaver).FomsSaveImage;
  if (!saver) return false;
  await (image instanceof Blob ? saver.fromBlob(image, filename) : saver.fromCanvas(image, filename));
  return true;
}
