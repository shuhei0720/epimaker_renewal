import { useMutation } from "@tanstack/react-query";
import { ApiError } from "../../lib/apiClient.ts";
import { describeError } from "../../lib/describeError.ts";
import { useFlash } from "../../lib/flash.tsx";
import { logout as sendLogout } from "./api.ts";

// ログアウトしてトップへ移す（AUTH-05）。
// ページごと読み直すので、前の会員のデータが画面のメモリに残らない
export function useLogout(): { logout: () => void; isPending: boolean } {
  const flash = useFlash();
  const leave = () => window.location.assign("/");
  const mutation = useMutation({
    mutationFn: sendLogout,
    onSuccess: leave,
    onError: (error) => {
      // すでにログインが切れていたなら、ログアウトできているのと同じ
      if (error instanceof ApiError && error.kind === "unauthenticated") leave();
      // それ以外の失敗では移動しない（ログインが残ったままなのに、できたように見せない）
      else flash.show(describeError(error), { kind: "error" });
    },
  });
  return {
    logout: () => {
      if (!mutation.isPending) mutation.mutate();
    },
    // 読み直しが終わるまで押せないままにする
    isPending: mutation.isPending || mutation.isSuccess,
  };
}
