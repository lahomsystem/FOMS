/** 견적 번호. 저장된 견적은 숫자, 화면에서 새로 만든 견적은 글이라 글로 바꿔 견준다. */

export function generateEstimateId(): string {
  return `est_${Date.now()}_${Math.random().toString(36).slice(2, 11)}`;
}

export function isSameId(one: unknown, other: unknown): boolean {
  return String(one) === String(other);
}

export function normalizeId(id: unknown): string | null {
  return id ? String(id) : null;
}
