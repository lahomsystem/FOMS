/** 옛 스크립트를 따로 떼어 돌릴 때 쓰는 만큼만 적은 타입. */
declare module 'node:vm' {
  export function createContext<T extends object>(names: T): T;
  export function runInContext(code: string, context: object, options: { filename: string }): unknown;
}
