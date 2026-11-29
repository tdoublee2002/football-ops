"use client";
import { useEffect, useState } from "react";
import { bindDevice, deviceActive, revokeDevice } from "./push-actions";
import { logout } from "./actions";

type InstallPrompt = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: string }>;
};
let installPrompt: InstallPrompt | null = null;
const marker = "/__football_binding",
  cache = "football-device-v1";
function capable() {
  return (
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window &&
    "caches" in window
  );
}
async function clearBrowser() {
  localStorage.removeItem("football-push-owner");
  localStorage.setItem("football-revoke", "pending");
  if ("caches" in window) await caches.delete(cache);
  if ("serviceWorker" in navigator) {
    const reg = await navigator.serviceWorker.getRegistration();
    (await reg?.getNotifications())?.forEach((n) => n.close());
    await (await reg?.pushManager?.getSubscription())?.unsubscribe();
  }
}
export function DeviceLifecycle({ owner }: { owner: string | null }) {
  const [update, setUpdate] = useState(false);
  useEffect(() => {
    let controlled = Boolean(navigator.serviceWorker?.controller);
    function controllerChanged() {
      if (controlled) setUpdate(true);
      controlled = true;
    }
    navigator.serviceWorker?.addEventListener("controllerchange", controllerChanged);
    function install(e: Event) {
      e.preventDefault();
      installPrompt = e as InstallPrompt;
      window.dispatchEvent(new Event("football-install"));
    }
    function installed() {
      installPrompt = null;
      window.dispatchEvent(new Event("football-install"));
    }
    function pageshow(e: PageTransitionEvent) {
      if (e.persisted) location.reload();
    }
    function sync(e: StorageEvent) {
      if (e.key === "football-account") location.reload();
    }
    window.addEventListener("beforeinstallprompt", install);
    window.addEventListener("appinstalled", installed);
    window.addEventListener("pageshow", pageshow);
    window.addEventListener("storage", sync);
    const prior = localStorage.getItem("football-account");
    if (prior !== (owner ?? "")) localStorage.setItem("football-account", owner ?? "");
    async function reconcileDevice() {
      const stored = localStorage.getItem("football-push-owner");
      const reg = stored && capable() ? await navigator.serviceWorker.getRegistration() : null;
      const expired = stored && (!reg || !(await reg.pushManager.getSubscription()));
      if (
        stored &&
        (localStorage.getItem("football-push-owner") !== owner ||
          !capable() ||
          Notification.permission !== "granted" ||
          expired)
      ) {
        await clearBrowser().catch(() => {});
      }
      if (localStorage.getItem("football-revoke") && owner && (await revokeDevice())) {
        localStorage.removeItem("football-revoke");
      }
    }
    function reconcile() {
      void reconcileDevice().catch(() => {});
    }
    reconcile();
    window.addEventListener("focus", reconcile);
    if ("serviceWorker" in navigator)
      void navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).catch(() => {});
    return () => {
      navigator.serviceWorker?.removeEventListener("controllerchange", controllerChanged);
      window.removeEventListener("focus", reconcile);
      window.removeEventListener("beforeinstallprompt", install);
      window.removeEventListener("appinstalled", installed);
      window.removeEventListener("pageshow", pageshow);
      window.removeEventListener("storage", sync);
    };
  }, [owner]);
  return update ? (
    <aside className="pwa-update" role="status">
      {"มีแอปรุ่นใหม่"} <button onClick={() => location.reload()}>โหลดใหม่</button>
    </aside>
  ) : null;
}
export function LogoutButton() {
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(false);
  return (
    <form
      action={async () => {
        setBusy(true);
        setError(false);
        try {
          await clearBrowser();
        } catch {
          /* The server also discards the binding cookie. */
        }
        localStorage.setItem("football-account", "");
        if (!navigator.onLine) {
          setError(true);
          setBusy(false);
          return;
        }
        await logout();
      }}
    >
      <button className="secondary" disabled={busy}>
        {busy ? "กำลังออกจากระบบ…" : "ออกจากระบบ"}
      </button>
      {error && <p role="alert">ปิดการแจ้งเตือนบนเครื่องนี้แล้ว เชื่อมต่ออินเทอร์เน็ตเพื่อออกจากระบบให้เสร็จ</p>}
    </form>
  );
}
export function DeviceSettings({ uid, eligible }: { uid: string; eligible: boolean }) {
  const [prompt, setPrompt] = useState(false),
    [installed, setInstalled] = useState(false),
    [supported, setSupported] = useState(false),
    [active, setActive] = useState(false),
    [denied, setDenied] = useState(false),
    [busy, setBusy] = useState(false),
    [note, setNote] = useState("");
  useEffect(() => {
    const sync = () => {
      setPrompt(!!installPrompt);
      setInstalled(matchMedia("(display-mode: standalone)").matches);
    };
    const inspect = async () => {
      sync();
      setSupported(capable());
      if (!capable()) return;
      setDenied(Notification.permission === "denied");
      const binding = await (await (await caches.open(cache)).match(marker))?.text();
      setActive(
        Boolean(
          binding &&
          Notification.permission === "granted" &&
          localStorage.getItem("football-push-owner") === uid &&
          (await deviceActive(binding)),
        ),
      );
    };
    void inspect().catch(() => setNote("ตรวจสอบการตั้งค่าไม่สำเร็จ"));
    window.addEventListener("football-install", sync);
    window.addEventListener("focus", inspect);
    return () => {
      window.removeEventListener("football-install", sync);
      window.removeEventListener("focus", inspect);
    };
  }, [uid]);
  async function toggle() {
    setBusy(true);
    setNote("");
    try {
      if (active) {
        await clearBrowser();
        await revokeDevice();
        setActive(false);
        return;
      }
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        setDenied(permission === "denied");
        setNote("ยังไม่ได้เปิดการแจ้งเตือน");
        return;
      }
      const reg = await navigator.serviceWorker.getRegistration();
      if (!reg?.active) throw Error("Worker unavailable");
      await clearBrowser();
      await revokeDevice();
      const raw = process.env.NEXT_PUBLIC_VAPID_PUBLIC_KEY || "";
      const key = Uint8Array.from(atob(raw.replace(/-/g, "+").replace(/_/g, "/")), (c) =>
        c.charCodeAt(0),
      );
      const sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: key,
      });
      const keys = sub.toJSON().keys;
      if (!keys) throw Error();
      const installation = localStorage.getItem("football-installation") || crypto.randomUUID();
      localStorage.setItem("football-installation", installation);
      const binding = await bindDevice({
        installation,
        endpoint: sub.endpoint,
        p256dh: keys.p256dh,
        auth: keys.auth,
      });
      await (await caches.open(cache)).put(marker, new Response(binding));
      localStorage.setItem("football-push-owner", uid);
      localStorage.removeItem("football-revoke");
      setActive(true);
    } catch {
      setNote("เปลี่ยนการตั้งค่าไม่สำเร็จ กรุณาลองอีกครั้ง");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="device-settings">
      <h2>แอปบนอุปกรณ์นี้</h2>
      {installed ? (
        <p>เปิดใช้งานแบบแอปแล้ว</p>
      ) : prompt ? (
        <button
          className="secondary"
          onClick={async () => {
            await installPrompt?.prompt();
            await installPrompt?.userChoice;
            installPrompt = null;
            setPrompt(false);
          }}
        >
          ติดตั้งแอป
        </button>
      ) : (
        <details>
          <summary>วิธีเพิ่มแอปลงหน้าจอหลัก</summary>
          <p>
            บน iPhone เปิดเมนูแชร์ แล้วเลือก “เพิ่มไปยังหน้าจอโฮม” บนอุปกรณ์อื่น เปิดเมนูเบราว์เซอร์แล้วเลือกติดตั้งแอป
            หากมีตัวเลือกนี้
          </p>
        </details>
      )}
      {eligible &&
        (supported && process.env.NEXT_PUBLIC_VAPID_PUBLIC_KEY ? (
          <>
            <button className="secondary" disabled={busy || (denied && !active)} onClick={toggle}>
              {active ? "ปิดการแจ้งเตือนบนเครื่องนี้" : "เปิดการแจ้งเตือนบนเครื่องนี้"}
            </button>
            {denied && <p>คุณปิดสิทธิ์ไว้ สามารถเปลี่ยนได้ในการตั้งค่าเบราว์เซอร์</p>}
          </>
        ) : (
          <p>การแจ้งเตือนแบบ Push ยังไม่พร้อมบนอุปกรณ์นี้</p>
        ))}
      <p role="status">{note}</p>
    </section>
  );
}
