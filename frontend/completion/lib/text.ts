/** 비어 있는 것은 빼고 가운뎃점으로 잇는다. */
export function joinDots(parts: readonly (string | null | undefined)[]): string {
  return parts.filter(Boolean).join(' · ');
}
