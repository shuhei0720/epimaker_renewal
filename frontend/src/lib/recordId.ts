// URL に含まれるレコードの番号を読む。1以上の整数（16桁まで）でなければ null
export function parseId(raw: string | undefined): number | null {
  return raw !== undefined && /^[1-9]\d{0,15}$/.test(raw) ? Number(raw) : null;
}
