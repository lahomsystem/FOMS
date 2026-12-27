/** 저절로 저장하기를 잠시 멈춰 두었는지 기억한다. */

/**
 * 저장 단추로 저장한 뒤에는 저절로 저장하지 않는다. 떠나는 화면이 방금 저장한 내용을 기기에 다시 적어, 다음에 열 때
 * 저장하지 않은 것으로 보이는 일을 막는다. 사람이 다시 고치면 풀린다.
 */
export let suspended = false;

/**
 * 이어쓸 초안을 불러오는 중("server" · 이 기기의 새 글까지 얹을 때는 "newer"). 양식에는 아직 다른 손님 글이 있어,
 * 이때 적으면 불러올 초안이 그 글로 덮인다.
 */
export let loading: '' | 'server' | 'newer' = '';

export function setSuspended(next: boolean): void {
  suspended = next;
}

export function setLoading(next: typeof loading): void {
  loading = next;
}
