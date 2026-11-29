"use server";
import { redirect } from "next/navigation";
import { authClient } from "@/lib/supabase";
import { memberApi } from "@/lib/membership";

export async function login() {
  if (
    !process.env.NEXT_PUBLIC_SUPABASE_URL ||
    !process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY ||
    !process.env.NEXT_PUBLIC_SITE_URL
  )
    redirect("/?error=config");
  const { data, error } = await (
    await authClient(true)
  ).auth.signInWithOAuth({
    provider: "facebook",
    options: {
      redirectTo: new URL("/auth/callback", process.env.NEXT_PUBLIC_SITE_URL).href,
      skipBrowserRedirect: true,
    },
  });
  redirect(error || !data.url ? "/?error=login" : data.url);
}
export async function logout() {
  const { revokeDevice } = await import("./push-actions");
  await revokeDevice();
  const { error } = await (await authClient(true)).auth.signOut({ scope: "local" });
  redirect(error ? "/?error=logout" : "/");
}
export async function saveName(form: FormData) {
  const res = await memberApi("me", { display_name: form.get("name") });
  redirect(res.ok ? "/?view=profile" : "/?view=profile&error=update");
}
export async function updateMember(form: FormData) {
  const id = String(form.get("id"));
  if (!/^[0-9a-f-]{36}$/i.test(id)) redirect("/?view=members&error=update");
  const res = await memberApi("admin/members/" + id, {
    membership_status: form.get("status"),
    role: form.get("role"),
    is_avatar: form.has("avatar"),
  });
  redirect(
    res.ok ? "/?view=members" : "/?view=members&error=" + (res.status === 409 ? "last" : "update"),
  );
}

export async function reviewMember(form: FormData) {
  const id = String(form.get("id"));
  const decision = form.get("decision");
  if (!/^[0-9a-f-]{36}$/i.test(id) || (decision !== "APPROVED" && decision !== "REJECTED"))
    redirect("/?view=members&error=update");
  const res = await memberApi("admin/members/" + id, { membership_status: decision });
  redirect(res.ok ? "/?view=members" : "/?view=members&error=update");
}
