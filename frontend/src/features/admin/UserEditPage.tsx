import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router";
import { Page } from "../../app/AppLayout.tsx";
import { ErrorView, NotFoundPage } from "../../app/ErrorPages.tsx";
import { describeError } from "../../lib/describeError.ts";
import { useFlash } from "../../lib/flash.tsx";
import { FormError } from "../../lib/ui/FormError.tsx";
import { Spinner } from "../../lib/ui/Spinner.tsx";
import { SESSION_KEY } from "../../lib/useAuth.ts";
import { useSubmit } from "../../lib/useSubmit.ts";
import { accountProblems, AccountFields } from "../users/AccountFields.tsx";
import type { AccountValues } from "../users/AccountFields.tsx";
import { ADMIN_USERS_KEY, getUser, setRole, updateUser } from "./api.ts";
import type { AdminUser } from "./api.ts";

const userKey = (id: number) => [ADMIN_USERS_KEY, "detail", id] as const;

function EditForm({ user }: { user: AdminUser }) {
  const client = useQueryClient();
  const flash = useFlash();
  const [values, setValues] = useState<AccountValues>({
    name: user.name,
    email: user.email ?? "",
    bio: user.bio ?? "",
    avatar: null,
  });
  const [fileKey, setFileKey] = useState(0);
  // 送信を試みたあとは、入力を直すたびに確かめ直す（直した時点でエラーが消える）
  const [checked, setChecked] = useState(false);
  const problems = checked ? accountProblems(values, user) : {};

  const form = useSubmit((input: AccountValues) => updateUser(user.id, input), {
    fields: ["name", "email", "bio", "avatar"],
    onSuccess: ({ user: updated }) => {
      client.setQueryData(userKey(user.id), updated);
      // 自分自身を編集した場合もあるので、ログイン中の会員情報と一覧を取り直す
      void client.invalidateQueries({ queryKey: SESSION_KEY });
      void client.invalidateQueries({ queryKey: [ADMIN_USERS_KEY, "list"] });
      void client.invalidateQueries({ queryKey: ["users"] });
      void client.invalidateQueries({ queryKey: ["episodes"] });
      setChecked(false);
      setValues({ name: updated.name, email: updated.email ?? "", bio: updated.bio ?? "", avatar: null });
      setFileKey((key) => key + 1);
      flash.show("保存されました");
    },
  });

  return (
    <section className="card p-4 sm:p-8">
      <header className="mb-5">
        <h2 className="text-lg font-bold text-slate-900">アカウント情報</h2>
        <p className="mt-1 text-sm text-slate-600">アカウント情報とメールアドレスを更新できます</p>
      </header>
      <form
        noValidate
        className="max-w-xl space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          setChecked(true);
          if (Object.keys(accountProblems(values, user)).length > 0) {
            form.reset();
            return;
          }
          form.submit({ ...values, email: user.can_change_email ? values.email : "" });
        }}
      >
        <FormError message={form.formError} />
        <AccountFields
          key={fileKey}
          values={values}
          onChange={setValues}
          errors={{ ...form.fieldErrors, ...problems }}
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
  const { id = "" } = useParams();
  const userId = /^[1-9]\d{0,15}$/.test(id) ? Number(id) : null;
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
