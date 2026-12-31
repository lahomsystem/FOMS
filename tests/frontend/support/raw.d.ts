/** Vite 가 `?raw` 로 읽어 주는 템플릿 원문. */
declare module '*.html?raw' {
  const text: string;
  export default text;
}

/** 옛 화면 스크립트의 원문. */
declare module '*.js?raw' {
  const text: string;
  export default text;
}
