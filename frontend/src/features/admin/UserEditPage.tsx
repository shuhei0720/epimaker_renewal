import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Page } from "../../app/AppLayout.tsx";
import { ErrorView, NotFoundPage } from "../../app/ErrorPages.tsx";
import { describeError } from "../../lib/describeError.ts";
import { useFlash } from "../../lib/flash.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { useIdParam } from "../../lib/ui/useIdParam.ts";
import { SESSION_KEY } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { EPISODES_KEY } from "../episodes/api.ts";
import { AccountFields } from "../users/AccountFields.tsx";
import type { AccountValues } from "../users/accountRules.ts";
import { USERS_KEY } from "../users/api.ts";
import { SectionHeader } from "../users/SectionHeader.tsx";
import { useAccountDraft } from "../users/useAccountDraft.ts";
import { ADMIN_USERS_KEY, getUser, setRole, updateUser } from "./api.ts";
import type { AdminUser } from "./api.ts";

const userKey = (id: number) => [ADMIN_USERS_KEY, "detail", id] as const;

function EditForm({ user }: { user: AdminUser }) {
  const client = useQueryClient();
  const flash = useFlash();
  const draft = useAccountDraft(user);
  const { values } = draft;

  const form = useSubmit((input: AccountValues) => updateUser(user.id, input), {
    fields: ["name", "email", "bio", "avatar"],
    onSuccess: ({ user: updated }) => {
      client.setQueryData(userKey(user.id), updated);
      // 自分自身を編集した場合もあるので、ログイン中の会員情報と一覧を取り直す
      void client.invalidateQueries({ queryKey: SESSION_KEY });
      void client.invalidateQueries({ queryKey: [ADMIN_USERS_KEY, "list"] });
      void client.invalidateQueries({ queryKey: [USERS_KEY] });
      void client.invalidateQueries({ queryKey: [EPISODES_KEY] });
      draft.reset(updated);
      flash.show("保存されました");
    },
  });

  return (
    <section className="card p-4 sm:p-8">
      <SectionHeader title="アカウント情報" description="アカウント情報とメールアドレスを更新できます" />
      <form
        noValidate
        className="max-w-xl space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          if (!draft.check()) {
            form.reset();
            return;
          }
          form.submit({ ...values, email: user.can_change_email ? values.email : "" });
        }}
      >
        <FormError message={form.formError} />
        <AccountFields
          key={draft.fileKey}
          values={values}
          onChange={draft.setValues}
          errors={{ ...form.fieldErrors, ...draft.problems }}
          avatarUrl={user.avatar_url}
          canChangeEmail={user.can_change_email}
        />
        <button type="submit" className="btn-primary" disabled={form.isPending}>
          保存
        </button>
      </form>
    </section>
  );
}

function RoleTable({ user }: { user: AdminUser }) {
  const client = useQueryClient();
  const flash = useFlash();
  const change = useMutation({
    mutationFn: (input: { roleId: number; assigned: boolean }) =>
      setRole(user.id, input.roleId, input.assigned),
    onSuccess: (updated) => {
      client.setQueryData(userKey(user.id), updated);
      // 自分のロールを変えた場合に備えて、ログイン中の会員情報を取り直す
      void client.invalidateQueries({ queryKey: SESSION_KEY });
    },
    onError: (error) => flash.show(describeError(error), { kind: "error" }),
  });

  return (
    <section className="card p-4 sm:p-8">
      <h2 className="text-lg font-bold text-slate-900">
        役割付与・削除（アドミンユーザーにのみ表示）
      </h2>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full max-w-xl text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              {["役割", "付与", "削除"].map((heading) => (
                <th key={heading} scope="col" className="px-4 py-3 font-semibold">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {user.roles.map((role) => (
              <tr key={role.id}>
                <td className="px-4 py-3 font-semibold">{role.name}</td>
                <td className="px-4 py-3">
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={role.assigned || change.isPending}
                    onClick={() => change.mutate({ roleId: role.id, assigned: true })}
                  >
                    役割付与
                  </button>
                </td>
                <td className="px-4 py-3">
                  <button
                    type="button"
                    className="btn-danger"
                    disabled={!role.assigned || change.isPending}
                    onClick={() => change.mutate({ roleId: role.id, assigned: false })}
                  >
                    役割削除
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// ユーザー編集（AD-02・AD-03）。パスワードの更新欄は出さない
export function UserEditPage() {
  const userId = useIdParam();
  const query = useQuery({
    queryKey: userKey(userId ?? 0),
    queryFn: () => getUser(userId ?? 0),
    enabled: userId !== null,
    staleTime: Infinity,
    gcTime: 0,
  });

  if (userId === null) return <NotFoundPage />;
  return (
    <Page title="アカウント">
      {query.isPending ? (
        <Spinner />
      ) : query.isError ? (
        <ErrorView error={query.error} />
      ) : (
        <div className="space-y-6">
          <EditForm key={query.data.id} user={query.data} />
          <RoleTable user={query.data} />
        </div>
      )}
    </Page>
  );
}
