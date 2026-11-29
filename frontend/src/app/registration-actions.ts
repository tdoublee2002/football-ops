"use server";
import { memberApi } from "@/lib/membership";
import type { Desired, Match } from "@/lib/matchday";

export async function readMatch(sid?: string): Promise<Match | null> {
  const response = await memberApi(
    "sessions/" + (sid && /^[a-f0-9-]{36}$/i.test(sid) ? sid : "current"),
  );
  if (!response.ok) throw new Error("Matchday unavailable");
  return response.json();
}
export async function submitRegistration(
  sid: string,
  desired: Desired,
): Promise<{ match: Match } | { error: string }> {
  if (!/^[a-f0-9-]{36}$/i.test(sid)) return { error: "invalid_session" };
  const res = await memberApi("sessions/" + sid + "/my-registration", desired, "PUT");
  if (res.ok) return { match: await res.json() };
  if (res.status === 409) return { error: (await res.json()).detail };
  return { error: res.status === 403 ? "forbidden" : "unavailable" };
}
