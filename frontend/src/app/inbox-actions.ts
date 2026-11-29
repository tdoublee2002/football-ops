"use server";
import { memberApi } from "@/lib/membership";

export async function readInbox(before: number | null) {
  const res = await memberApi("notifications" + (before ? "?before=" + Number(before) : ""));
  if (!res.ok) throw new Error("inbox");
  return res.json() as Promise<{
    items: {
      id: number;
      title: string;
      message: string;
      created_at: string;
      read_at: string | null;
      urgent: boolean;
      href: string;
    }[];
    next: number | null;
  }>;
}
export async function unreadCount() {
  const res = await memberApi("notifications/unread-count");
  if (!res.ok) throw new Error("count");
  return (await res.json()).count as number;
}
export async function markRead(id: number | null) {
  const res =
    id === null
      ? await memberApi("notifications/read-all", {}, "POST")
      : await memberApi("notifications/" + Number(id) + "/read", {});
  if (!res.ok) throw new Error("read");
}
