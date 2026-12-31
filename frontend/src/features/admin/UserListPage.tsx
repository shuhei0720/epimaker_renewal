import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import { Page } from "../../app/AppLayout.tsx";
import { ErrorView } from "../../app/ErrorPages.tsx";
import { describeError } from "../../lib/describeError.ts";
import { useFlash } from "../../lib/flash.tsx";
import { Avatar } from "../../lib/ui/Avatar.tsx";
import { Pagination } from "../../lib/ui/Pagination.tsx";
import { isPastLastPage, PastLastPage } from "../../lib/ui/PastLastPage.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { usePageParam } from "../../lib/ui/usePageParam.ts";
import { ADMIN_USERS_KEY, deleteUser, listUsers } from "./api.ts";

// ユーザー一覧（AD-01）。管理者だけが開ける
export function UserListPage() {
  const page = usePageParam();
  const client = useQueryClient();
  const flash = useFlash();
  const query = useQuery({
    queryKey: [ADMIN_USERS_KEY, "list", page],
    queryFn: () => listUsers(page),
  });
  const remove = useMutation({
    mutationFn: (id: number) => deleteUser(id),
    onSuccess: ({ message }) => {
      // 削除された会員の投稿は「削除されたユーザー」の表示に変わるので、取得済みの結果をすべて取り直す
      void client.invalidateQueries();
      flash.show(message);
    },
    onError: (error) => flash.show(describeError(error), { kind: "error" }),
  });

  return (
    <Page title="ユーザー一覧" wide>
      {query.isPending ? (
        <Spinner />
      ) : query.isError ? (
        <ErrorView error={query.error} />
      ) : isPastLastPage({ page: query.data.page, count: query.data.items.length }) ? (
        <PastLastPage perPage={query.data.per_page} total={query.data.total} />
      ) : (
        <>
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  {["＃", "名前", "Email", "アバター", "編集", "削除"].map((heading) => (
                    <th key={heading} scope="col" className="px-4 py-3 font-semibold">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {query.data.items.map((user) => (
                  <tr key={user.id}>
                    <td className="px-4 py-3">{user.id}</td>
                    <td className="px-4 py-3 break-all">{user.name}</td>
                    <td className="px-4 py-3 break-all">{user.email}</td>
                    <td className="px-4 py-3">
                      <Avatar src={user.avatar_url} size="sm" />
                    </td>
                    <td className="px-4 py-3">
                      <Link to={`/profile/adedit/${user.id}`} className="btn-secondary">
                        編集
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        className="btn-danger"
                        disabled={remove.isPending}
                        onClick={() => {
                          if (window.confirm("本当に削除しますか？")) remove.mutate(user.id);
                        }}
                      >
                        削除
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={query.data.page} perPage={query.data.per_page} total={query.data.total} />
        </>
      )}
    </Page>
  );
}
