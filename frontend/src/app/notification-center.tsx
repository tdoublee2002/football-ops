"use client";
import {
  QueryClient,
  QueryClientProvider,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "./navigation-link";
import { markRead, readInbox, unreadCount } from "./inbox-actions";

export function AccountQueries({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () => new QueryClient({ defaultOptions: { queries: { retry: false } } }),
  );
  useEffect(() => {
    function refresh(event: MessageEvent) {
      if (event.source === navigator.serviceWorker.controller && event.data === "inbox-updated")
        void client.invalidateQueries({ queryKey: ["notifications"] });
    }
    navigator.serviceWorker?.addEventListener("message", refresh);
    return () => navigator.serviceWorker?.removeEventListener("message", refresh);
  }, [client]);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
export function InboxBell() {
  const q = useQuery({ queryKey: ["notifications", "count"], queryFn: unreadCount });
  return (
    <Link
      className="bell"
      href="/?view=notifications"
      aria-label={"การแจ้งเตือน" + (q.data ? " · ยังไม่อ่าน " + q.data + " รายการ" : "")}
    >
      <Bell />
      {!!q.data && <span className="unread-dot" />}
    </Link>
  );
}
export function NotificationCenter() {
  const client = useQueryClient(),
    router = useRouter();
  const unread = useQuery({ queryKey: ["notifications", "count"], queryFn: unreadCount });
  const q = useInfiniteQuery({
    queryKey: ["notifications", "list"],
    initialPageParam: null as number | null,
    queryFn: ({ pageParam }) => readInbox(pageParam),
    getNextPageParam: (last) => last.next,
  });
  const mark = useMutation({
    mutationFn: ({ id }: { id: number | null; href?: string }) => markRead(id),
    onSuccess: async (_, arg) => {
      await client.invalidateQueries({ queryKey: ["notifications"] });
      if (arg.href) router.push(arg.href);
    },
  });
  const items = q.isError ? [] : (q.data?.pages.flatMap((p) => p.items) ?? []);
  return (
    <div className="inbox">
      {q.isPending && <p role="status">กำลังโหลดการแจ้งเตือน…</p>}
      {q.isError && (
        <p role="alert">
          โหลดการแจ้งเตือนไม่สำเร็จ <button onClick={() => q.refetch()}>ลองอีกครั้ง</button>
        </p>
      )}
      {q.isSuccess && !items.length && <p>ยังไม่มีการแจ้งเตือน</p>}
      {(Boolean(unread.data) || items.some((n) => !n.read_at)) && (
        <button
          className="inbox-read-all"
          disabled={mark.isPending}
          onClick={() => mark.mutate({ id: null })}
        >
          อ่านทั้งหมด
        </button>
      )}
      {items.map((n) => (
        <button
          key={n.id}
          className="inbox-item"
          data-unread={!n.read_at}
          disabled={mark.isPending}
          onClick={() => mark.mutate({ id: n.id, href: n.href })}
        >
          <strong>{n.title}</strong>
          <span>{n.message}</span>
          <small>
            {!n.read_at && "ยังไม่อ่าน · "}
            {new Date(n.created_at).toLocaleString("th-TH", {
              timeZone: "Asia/Bangkok",
              dateStyle: "short",
              timeStyle: "short",
            })}
          </small>
        </button>
      ))}
      {mark.isError && <p role="alert">บันทึกสถานะการอ่านไม่สำเร็จ กรุณาลองอีกครั้ง</p>}
      {q.hasNextPage && (
        <button
          className="secondary"
          disabled={q.isFetchingNextPage}
          onClick={() => q.fetchNextPage()}
        >
          ดูเพิ่มเติม
        </button>
      )}
    </div>
  );
}
