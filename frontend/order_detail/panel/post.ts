/** 대시보드에서 고친 것을 서버에 저장한다. */

/** 답이 JSON 이 아니면 터진다. 부른 쪽이 잡아 화면에 알린다. */
export async function postJson<Answer>(url: string, body: object): Promise<{ ok: boolean; data: Answer }> {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: JSON.stringify(body)
  });
  const data: Answer = await response.json();
  return { ok: response.ok, data };
}
