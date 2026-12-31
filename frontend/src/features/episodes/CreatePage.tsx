import { useQueryClient } from "@tanstack/react-query";
import { Page } from "../../app/AppLayout.tsx";
import { useFlash } from "../../lib/flash.tsx";
import { USERS_KEY } from "../users/api.ts";
import { createEpisode, EPISODES_KEY } from "./api.ts";
import { EpisodeForm } from "./EpisodeForm.tsx";
import { EMPTY_VALUES } from "./fields.ts";

// 作成画面（EP-01〜04）。保存後もこの画面のまま、欄を空にして完了を知らせる
export function CreatePage() {
  const client = useQueryClient();
  const flash = useFlash();
  return (
    <Page title="エピソード作成画面">
      <EpisodeForm
        mode="create"
        initial={EMPTY_VALUES}
        send={(values, isPublic) => createEpisode({ ...values, is_public: isPublic })}
        onSaved={() => {
          void client.invalidateQueries({ queryKey: [EPISODES_KEY] });
          void client.invalidateQueries({ queryKey: [USERS_KEY] });
          flash.show("お疲れ様でした！エピソードを保存しました！");
        }}
      />
    </Page>
  );
}
