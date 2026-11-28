import { authClient } from "./supabase";

export type Status = "PENDING" | "APPROVED" | "REJECTED" | "SUSPENDED";
export type Member = {
  id: string;
  display_name: string;
  membership_status: Status;
  role: "ADMIN" | "PLAYER";
  is_avatar: boolean;
};
export async function memberApi(path: string, body?: object, method = body ? "PATCH" : "GET") {
  const { data } = await (await authClient()).auth.getSession();
  if (!data.session) return new Response(null, { status: 401 });
  // FastAPI independently verifies this token and reads the current DB permissions.
  try {
    return await fetch(new URL("/api/v1/" + path, process.env.NEXT_PUBLIC_API_URL), {
      method,
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
      redirect: "error",
      headers: {
        Authorization: "Bearer " + data.session.access_token,
        "Content-Type": "application/json",
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    return new Response(null, { status: 503 });
  }
}
