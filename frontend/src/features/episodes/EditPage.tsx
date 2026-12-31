import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router";
import { Page } from "../../app/AppLayout.tsx";
import { ErrorView, ForbiddenPage, NotFoundPage } from "../../app/ErrorPages.tsx";
import { useFlash } from "../../lib/flash.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { EPISODES_KEY, getEpisode, updateEpisode } from "./api.ts";
import { EpisodeForm } from "./EpisodeForm.tsx";
import { toFormValues } from "./fields.ts";

export const episodeKey = (id: number) => [EPISODES_KEY, "detail", id] as const;

// URL の番号。数字でなければ「見つかりません」にする
export function useEpisodeId(): number | null {
  const { id = "" } = useParams();
  return /^[1-9]\d{0,15}$/.test(id) ? Number(id) : null;
}

// 編集画面（EP-08）。作成者本人だけが開ける
export function EditPage() {
  const id = useEpisodeId();
  const client = useQueryClient();
  const flash = useFlash();
  const query = useQuery({
    // 開くたびに最新を取り、入力中は裏で取り直さない（フォームの初期値と食い違わせない）
    queryKey: [EPISODES_KEY, "edit", id],
    queryFn: () => getEpisode(id ?? 0),
    enabled: id !== null,
    staleTime: Infinity,
    gcTime: 0,
  });

  if (id === null) return <NotFoundPage />;
  if (query.isPending) return <Spinner />;
  if (query.isError) return <ErrorView error={query.error} />;
  if (!query.data.can_edit) return <ForbiddenPage />;

  return (
    <Page title="エピソード編集画面">
      <EpisodeForm
        mode="edit"
        initial={toFormValues(query.data)}
        send={(values) => updateEpisode(id, values)}
        onSaved={() => {
          void client.invalidateQueries({ queryKey: [EPISODES_KEY], refetchType: "none" });
          flash.show("エピソードを更新しました！");
        }}
      />
    </Page>
  );
}
