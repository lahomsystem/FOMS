/** 이 문서를 받은 사람. 틀이 `#frame-user` 에 적어 둔다. */

const user = (): DOMStringMap => document.getElementById('frame-user')?.dataset ?? {};

export const isSignedIn = (): boolean => user().signedIn === '1';

export const role = (): string => user().role ?? '';
