/** Vite 가 `?raw` 로 읽어 주는 옛 스크립트의 글. */
declare module '*.js?raw' {
  const text: string;
  export default text;
}
