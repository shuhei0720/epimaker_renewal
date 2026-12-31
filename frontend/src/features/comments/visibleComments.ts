type Input<T> = {
  // サーバーから読み込み済みのコメント（古い順）
  loaded: T[];
  // この画面で投稿した分と、投稿した時刻
  added: { comment: T; at: number }[];
  // この画面で削除したコメントの番号
  removed: number[];
  // まだ読み込んでいないページがあるか
  hasNextPage: boolean;
  // 最後にサーバーから取り直した時刻
  dataUpdatedAt: number;
};

// 画面に出すコメントを決める。読み込み済みのページと、この画面で投稿した分を、重複なく古い順に並べる
export function visibleComments<T extends { id: number }>({
  loaded,
  added,
  removed,
  hasNextPage,
  dataUpdatedAt,
}: Input<T>): T[] {
  const loadedIds = new Set(loaded.map((comment) => comment.id));
  // すべて読み込み済みで、投稿より後に取り直してあれば、サーバーの一覧が正しい
  // （別のタブや端末で消したコメントを、画面で足した分として出し続けない）
  const stillNeeded = added
    .filter(({ comment }) => !loadedIds.has(comment.id))
    .filter(({ at }) => hasNextPage || at >= dataUpdatedAt)
    .map(({ comment }) => comment);
  return [...loaded, ...stillNeeded].filter((comment) => !removed.includes(comment.id));
}
