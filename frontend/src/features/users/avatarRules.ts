// プロフィール画像を送る前に、画面で確かめること（D-09）。
// 大きすぎるファイルは、サーバーに届く前にホスティング側で断られて原因が分からなくなるので、
// 選んだ時点で欄のエラーにする。画像として正しいかどうかは、サーバーが確かめる
export const MAX_AVATAR_BYTES = 1_048_576;
export const AVATAR_TOO_LARGE = "プロフィール画像は、1MB以下のファイルを指定してください。";

export function avatarProblem(file: { size: number } | null): string | null {
  if (file && file.size > MAX_AVATAR_BYTES) return AVATAR_TOO_LARGE;
  return null;
}
