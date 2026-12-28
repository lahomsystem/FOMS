/** Vite 가 `?raw` 로 읽어 주는 옛 스크립트 원문. 옛 화면과 견주는 시험에서만 쓴다. */
declare module '*.js?raw' {
  const text: string;
  export default text;
}
