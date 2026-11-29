/* The only local record is a random active binding. All application data stays on the network. */
const bindingCache = "football-device-v1";
const marker = "/__football_binding";
self.addEventListener("install", (event) => event.waitUntil(self.skipWaiting()));
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (event) => {
  if (
    event.request.mode === "navigate" &&
    event.request.method === "GET" &&
    new URL(event.request.url).pathname === "/"
  ) {
    event.respondWith(
      fetch(event.request).catch(
        () =>
          new Response("เชื่อมต่ออินเทอร์เน็ตเพื่อเปิดนัดเตะบอล แล้วโหลดหน้าอีกครั้ง", {
            status: 503,
            headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store" },
          }),
      ),
    );
  }
});
async function checked(data) {
  if (!data || !Number.isSafeInteger(data.id) || typeof data.binding !== "string") return null;
  const current = async () => (await (await caches.open(bindingCache)).match(marker))?.text();
  if ((await current()) !== data.binding) return null;
  const res = await fetch(
    "/api/push/check?" + new URLSearchParams({ binding: data.binding, id: String(data.id) }),
    { credentials: "same-origin", cache: "no-store", redirect: "error" },
  );
  if (!res.ok || (await current()) !== data.binding) return null;
  const { href } = await res.json();
  return typeof href === "string" && href.startsWith("/?") ? href : null;
}
self.addEventListener("push", (event) => {
  event.waitUntil(
    (async () => {
      const data = event.data?.json();
      if (!(await checked(data))) return;
      await self.registration.showNotification("ไอ้ลัค.", {
        body: "มีการแจ้งเตือนสำหรับคุณ",
        icon: "/icons/pitch-192.png",
        tag: "football-" + data.id,
        data: { id: data.id, binding: data.binding },
      });
      for (const client of await self.clients.matchAll({ type: "window" }))
        client.postMessage("inbox-updated");
    })(),
  );
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(
    (async () => {
      const href = await checked(event.notification.data);
      if (href) await self.clients.openWindow(href);
    })(),
  );
});
