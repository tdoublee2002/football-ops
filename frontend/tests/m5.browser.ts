import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { createECDH, randomBytes } from "node:crypto";
const admin = "00000000-0000-4000-8000-000000000001";
const sid = "03000000-0000-4000-8000-000000000001";
function sql(statement: string) {
  const ctr = process.env.FIXTURE_CONTAINER;
  if (!ctr || !/^[0-9a-f]{64}$/.test(ctr)) throw Error("Disposable fixture required");
  return execFileSync(
    "docker",
    [
      "exec",
      "-i",
      ctr,
      "psql",
      "-XAt",
      "-v",
      "ON_ERROR_STOP=1",
      "-U",
      "migrator",
      "-d",
      "football_ops_test",
    ],
    { input: statement },
  )
    .toString()
    .trim();
}
test("installed shell, private inbox, sharing and explicit installation binding", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write", "notifications"]);
  const subscription = {
    endpoint: "https://fcm.googleapis.com/fcm/send/browser-fixture",
    keys: {
      p256dh: createECDH("prime256v1").generateKeys().toString("base64url"),
      auth: randomBytes(16).toString("base64url"),
    },
  };
  await context.addInitScript((value) => {
    // Only the OS subscription prompt/provider are simulated.
    let has = !!localStorage.getItem("mock-enabled");
    const sub = {
      endpoint: value.endpoint,
      toJSON: () => value,
      unsubscribe: async () => {
        has = false;
        localStorage.removeItem("mock-enabled");
        return true;
      },
    };
    Object.defineProperty(PushManager.prototype, "subscribe", {
      value: async () => {
        has = true;
        localStorage.setItem("mock-enabled", "1");
        return sub;
      },
    });
    Object.defineProperty(PushManager.prototype, "getSubscription", {
      value: async () => (has ? sub : null),
    });
  }, subscription);
  await page.goto("/");
  await expect(page.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" })).toBeVisible();
  await page.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" }).click();
  await expect(page.getByRole("heading", { name: "Egoists." })).toBeVisible();
  const manifest = await (await page.request.get("/manifest.webmanifest")).json();
  expect(manifest.display).toBe("standalone");
  expect(manifest.icons.some((i: { purpose: string }) => i.purpose === "maskable")).toBeTruthy();
  for (const icon of manifest.icons) expect((await page.request.get(icon.src)).status()).toBe(200);
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBeTruthy();
  await page.getByRole("link", { name: "การแจ้งเตือน" }).click();
  await expect(page.getByText("ยังไม่มีการแจ้งเตือน")).toBeVisible();
  sql(
    `INSERT INTO football_ops.notification_receipts VALUES('browser',now());INSERT INTO football_ops.notifications(source,recipient,kind,audience,title,message,session_id,urgent,created_at,expires_at) VALUES('browser','${admin}','registration_open','members','เปิดลงชื่อเตะบอล','เวลาที่เสนอ · ยังไม่ยืนยันการจอง','${sid}',false,now(),now()+interval '1 day');`,
  );
  await page.reload();
  await expect(page.locator(".inbox-item")).toHaveAttribute("data-unread", "true");
  await page.screenshot({ path: test.info().outputPath("notifications-390.png") });
  await page.getByRole("button", { name: "อ่านทั้งหมด" }).click();
  await expect(page.locator(".inbox-item")).toHaveAttribute("data-unread", "false");
  await page.locator(".inbox-item").click();
  await expect(page).toHaveURL(new RegExp("sid=" + sid));
  await page.getByRole("button", { name: "แชร์นัดเตะบอล" }).click();
  const summary = await page.getByRole("textbox", { name: "ข้อความสำหรับแชร์" }).inputValue();
  expect(summary).toContain("ยังไม่ยืนยันการจอง");
  expect(summary).toContain("Polo Football Park");
  expect(summary).toContain("0/21");
  expect(summary).toContain("/?sid=" + sid);
  await page.screenshot({ path: test.info().outputPath("share-390.png") });
  await page.getByRole("button", { name: "คัดลอกข้อความ" }).click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(summary);
  await page.evaluate(() => {
    Object.defineProperty(navigator, "share", {
      configurable: true,
      value: async () => {
        throw new Error("No native share target");
      },
    });
    Object.defineProperty(navigator.clipboard, "writeText", {
      value: async () => {
        throw new Error("Clipboard denied");
      },
    });
  });
  await page.getByRole("button", { name: "แชร์ผ่านแอป" }).click();
  await expect(page.getByRole("dialog").getByRole("status")).toContainText(/คัดลอก/);
  await page.getByRole("button", { name: "ปิด", exact: true }).click();
  await page.getByRole("link", { name: "โปรไฟล์", exact: true }).click();
  await page.getByRole("button", { name: "เปิดการแจ้งเตือนบนเครื่องนี้" }).click();
  await expect(page.getByRole("button", { name: "ปิดการแจ้งเตือนบนเครื่องนี้" })).toBeVisible();
  await expect
    .poll(() => sql("SELECT count(*) FROM football_ops.push_subscriptions WHERE active"))
    .toBe("1");
  const keys = await page.evaluate(async () => {
    const c = await caches.open("football-device-v1");
    return (await c.keys()).map((r) => new URL(r.url).pathname);
  });
  expect(keys).toEqual(["/__football_binding"]);
  // Exercise the installed worker without sending to an external notification service.
  const binding = sql("SELECT id FROM football_ops.push_subscriptions WHERE active");
  sql(`INSERT INTO football_ops.booking_tasks(session_id,kind) VALUES('${sid}','CANCEL');
    INSERT INTO football_ops.notification_receipts VALUES('worker',now());
    INSERT INTO football_ops.notifications(source,recipient,kind,audience,title,message,session_id,task_id,urgent,created_at,expires_at)
    SELECT 'worker','${admin}','awaiting_assignment','admin','งานรอมอบหมาย','ตรวจสอบงาน','${sid}',id,false,now(),now()+interval '1 hour' FROM football_ops.booking_tasks;
    INSERT INTO football_ops.push_deliveries(notification_id,subscription_id,due_at) SELECT id,'${binding}',now() FROM football_ops.notifications WHERE source='worker';`);
  const nid = Number(sql("SELECT id FROM football_ops.notifications WHERE source='worker'"));
  const cdp = await context.newCDPSession(page);
  let registrationId = "";
  cdp.on("ServiceWorker.workerRegistrationUpdated", (e) => {
    for (const r of e.registrations)
      if (r.scopeURL === "http://127.0.0.1:4821/" && !r.isDeleted)
        registrationId = r.registrationId;
  });
  await cdp.send("ServiceWorker.enable");
  await expect.poll(() => registrationId).not.toBe("");
  await cdp.send("ServiceWorker.startWorker", { scopeURL: "http://127.0.0.1:4821/" });
  await expect(async () => {
    const sw = context.serviceWorkers().at(-1);
    expect(sw).toBeDefined();
    await sw!.evaluate(() => {
      Object.defineProperty(ServiceWorkerRegistration.prototype, "showNotification", {
        configurable: true,
        value: async (title: string, opts: NotificationOptions) => {
          Object.assign(self, { m5Shown: { title, opts } });
        },
      });
    });
  }).toPass({ timeout: 5000 });
  const payload = JSON.stringify({ id: nid, binding });
  await cdp.send("ServiceWorker.deliverPushMessage", {
    origin: "http://127.0.0.1:4821",
    registrationId,
    data: payload,
  });
  await expect
    .poll(() =>
      context
        .serviceWorkers()
        .at(-1)
        ?.evaluate(() => Reflect.get(self, "m5Shown")?.opts?.tag)
        .catch(() => null),
    )
    .toBe("football-" + nid);
  const privateCheck = "/api/push/check?binding=" + binding + "&id=" + nid;
  expect((await (await page.request.get(privateCheck)).json()).href).toContain("view=tasks");
  await page.screenshot({ path: test.info().outputPath("profile-390.png") });
  await page.getByRole("button", { name: "ออกจากระบบ", exact: true }).click();
  await expect(page.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" })).toBeVisible();
  expect(sql("SELECT count(*) FROM football_ops.push_subscriptions WHERE active")).toBe("0");
  expect((await page.request.get(privateCheck)).status()).toBe(404);
  await page.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" }).click();
  await expect(page.getByRole("heading", { name: "Egoists." })).toBeVisible();
  await page.getByRole("link", { name: "การแจ้งเตือน" }).click();
  await expect(page.getByText("ยังไม่มีการแจ้งเตือน")).toBeVisible();
  await page.getByRole("link", { name: "โปรไฟล์", exact: true }).click();
  await expect(page.getByRole("button", { name: "เปิดการแจ้งเตือนบนเครื่องนี้" })).toHaveCount(0);
  await page.setViewportSize({ width: 320, height: 568 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBeTruthy();
  await context.setOffline(true);
  await page.goto("/").catch(() => {});
  await expect(page.getByText(/เชื่อมต่ออินเทอร์เน็ตเพื่อเปิดนัดเตะบอล/)).toBeVisible();
});

test("share text separates confirmed players, guests and FIFO waiters", async () => {
  const { sessionMessage } = await import("../src/lib/share");
  const p = (name: string, status: "CONFIRMED" | "WAITLISTED", guest = false) => ({
    id: name,
    name,
    status,
    owned: false,
    is_self: !guest,
    sponsor_name: guest ? "Private sponsor" : null,
    waiting_position: null,
  });
  const data = {
    id: sid,
    status: "BOOKED",
    venue: "Polo",
    field: "2",
    kickoff: "2027-01-09T06:00:00Z",
    duration_minutes: 150,
    confirmed_booking: true,
    registration_open: true,
    participants: [
      p("หนึ่ง", "CONFIRMED"),
      p("แขก", "CONFIRMED", true),
      p("สอง", "WAITLISTED"),
      p("สาม", "WAITLISTED"),
    ],
    registration: { revision: 0, participants: [] },
  };
  const text = sessionMessage(data, "https://football.example");
  expect(text).toContain("13:00–15:30");
  expect(text).toContain("ยืนยันการจองแล้ว");
  expect(text).toContain("2/21 คน\n1. หนึ่ง\n2. แขก\n\nคิวสำรอง\n1. สอง\n2. สาม");
  expect(text).not.toContain("Private sponsor");
  expect(text).toContain("https://football.example/?sid=" + sid);
  expect(
    sessionMessage(
      { ...data, status: "CANCELLED", confirmed_booking: false },
      "https://football.example",
    ),
  ).toContain("ยกเลิกนัดแล้ว");
});

test("worker replacement and installation guidance on a narrow standalone viewport", async ({
  page,
  context,
}) => {
  await context.addInitScript(() => {
    const media = window.matchMedia.bind(window);
    window.matchMedia = (q: string) => {
      const result = media(q);
      if (q === "(display-mode: standalone)")
        Object.defineProperty(result, "matches", { value: true });
      return result;
    };
  });
  await page.goto("/");
  await page.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" }).click();
  await page.getByRole("link", { name: "โปรไฟล์", exact: true }).click();
  await expect(page.getByText("เปิดใช้งานแบบแอปแล้ว")).toBeVisible();
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  await expect.poll(() => page.evaluate(() => !!navigator.serviceWorker.controller)).toBeTruthy();
  await page.evaluate(() =>
    navigator.serviceWorker.register("/sw.js?update-fixture=2", { scope: "/" }).then(() => true),
  );
  await expect(page.getByRole("button", { name: "โหลดใหม่", exact: true })).toBeVisible();
  await page.setViewportSize({ width: 320, height: 568 });
  await expect(page.getByRole("navigation", { name: "เมนูหลัก" })).toBeInViewport();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBeTruthy();
});

test("unsupported push still permits ordinary navigation and installation help", async ({
  page,
  context,
}) => {
  await context.addInitScript(() => {
    Reflect.deleteProperty(window, "PushManager");
  });
  await page.goto("/");
  await page.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" }).click();
  await page.getByRole("link", { name: "โปรไฟล์", exact: true }).click();
  const help = page.getByText("วิธีเพิ่มแอปลงหน้าจอหลัก");
  await expect(help.or(page.getByRole("button", { name: "ติดตั้งแอป" }))).toBeVisible();
  if (await help.isVisible()) {
    await help.click();
    await expect(page.getByText(/บน iPhone เปิดเมนูแชร์/)).toBeVisible();
  } else await expect(page.getByRole("button", { name: "ติดตั้งแอป" })).toBeVisible();
  await expect(page.getByRole("link", { name: "การแจ้งเตือน" })).toBeVisible();
});

test("admin opens first match and approves a member who joins the shared roster", async ({
  page,
  context,
  browser,
}) => {
  sql(
    "TRUNCATE football_ops.football_sessions CASCADE;UPDATE football_ops.users SET membership_status='PENDING' WHERE role='PLAYER'",
  );
  await context.addCookies([
    { name: "fixture_persona", value: "admin", url: "http://127.0.0.1:4822" },
  ]);
  await page.goto("/");
  await page.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" }).click();
  await page.getByRole("link", { name: "จองสนาม", exact: true }).click();
  await expect(page.getByText("ยังไม่มีนัดเตะ")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: test.info().outputPath("open-registration-empty-390.png") });
  await page.locator("summary").filter({ hasText: "เปิดนัดให้ลงชื่อ" }).click();
  const date = new Date();
  date.setUTCDate(date.getUTCDate() + 7 + (6 - date.getUTCDay()));
  await page.getByLabel("วันเตะ").fill(date.toISOString().slice(0, 10));
  for (const width of [390, 320]) {
    await page.setViewportSize({ width, height: width === 320 ? 568 : 844 });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    ).toBeTruthy();
    await page.screenshot({
      path: test.info().outputPath("open-registration-" + width + ".png"),
      animations: "disabled",
    });
  }
  await page.getByRole("button", { name: "ยืนยันเปิดรับลงชื่อ" }).click();
  await expect(page.getByText("เวลาที่เสนอ · ยังไม่ยืนยันสนาม")).toBeVisible();
  const match = page.url();
  const player = await browser.newContext();
  try {
    await player.addCookies([
      { name: "fixture_persona", value: "player", url: "http://127.0.0.1:4822" },
    ]);
    const friend = await player.newPage();
    await friend.goto(match);
    await friend.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" }).click();
    await expect(friend.getByRole("heading", { name: "รออนุมัติสมาชิก" })).toBeVisible();
    await page.getByRole("link", { name: "สมาชิก", exact: true }).click();
    await page.getByRole("button", { name: "อนุมัติสมาชิก", exact: true }).click();
    await expect(page.getByText("ไม่มีคำขอรออนุมัติ")).toBeVisible();
    await friend.goto(match);
    await friend.getByRole("button", { name: "ลงชื่อเตะบอล", exact: true }).click();
    await friend.getByRole("button", { name: "ยืนยันการลงชื่อ 1 คน" }).click();
    await expect(friend.locator(".count")).toHaveText("1/21");
    await page.goto(match);
    await expect(page.locator(".count")).toHaveText("1/21");
    await page.getByRole("link", { name: "จองสนาม", exact: true }).click();
    await page.locator("summary").filter({ hasText: "บันทึกผลยืนยันจากสนาม" }).click();
    await page.getByRole("button", { name: "สนามยืนยันช่วงเวลานี้แล้ว" }).click();
    await friend.reload();
    await expect(friend.getByText("จองสนามแล้ว", { exact: true })).toBeVisible();
    await friend.getByRole("button", { name: "จัดการการลงชื่อ" }).click();
    await friend.getByRole("button", { name: /ลงชื่อให้ตัวเอง/ }).click();
    await friend.getByRole("button", { name: "ยืนยันการเปลี่ยนแปลง" }).click();
    await expect(friend.locator(".count")).toHaveText("0/21");
    await page.goto(match);
    await expect(page.locator(".count")).toHaveText("0/21");
  } finally {
    await player.close();
  }
});

test("username signup, approval and repeat sign-in preserve the player identity", async ({
  page,
  browser,
}) => {
  const handle = "บอลFriendly";
  const password = randomBytes(18).toString("hex");
  const uid = "00000000-0000-4000-8000-000000000003";
  await page.goto("/");
  await page.getByRole("button", { name: "สมัครสมาชิกใหม่" }).click();
  await page.getByLabel("ชื่อผู้ใช้", { exact: true }).fill(handle);
  await page.getByLabel("อีเมลติดต่อ").fill("admin@example.test");
  await page.getByLabel("รหัสผ่าน", { exact: true }).fill(password);
  for (const width of [320, 390]) {
    await page.setViewportSize({ width, height: width === 320 ? 568 : 844 });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    ).toBeTruthy();
    await page.getByRole("region", { name: "ปลดล็อกอีโก้ของนาย" }).screenshot({
      path: test.info().outputPath("username-signup-" + width + ".png"),
      animations: "disabled",
    });
  }
  await page.getByRole("button", { name: "ส่งคำขอสมัครสมาชิก" }).click();
  await expect(page.getByRole("heading", { name: "รออนุมัติสมาชิก" })).toBeVisible();
  expect(
    sql("SELECT role || '/' || membership_status FROM football_ops.users WHERE id='" + uid + "'"),
  ).toBe("PLAYER/PENDING");
  const adminContext = await browser.newContext();
  try {
    await adminContext.addCookies([
      { name: "fixture_persona", value: "admin", url: "http://127.0.0.1:4822" },
    ]);
    const organizer = await adminContext.newPage();
    await organizer.goto("/");
    await organizer.getByRole("button", { name: "เข้าสู่ระบบด้วย Facebook" }).click();
    await organizer.getByRole("link", { name: "สมาชิก", exact: true }).click();
    await organizer
      .locator("form.request-card")
      .filter({ hasText: handle })
      .getByRole("button", { name: "อนุมัติสมาชิก", exact: true })
      .click();
    await expect(organizer.locator("form.request-card").filter({ hasText: handle })).toHaveCount(0);
    await page.getByRole("button", { name: "ตรวจสอบสถานะอีกครั้ง" }).click();
    await page.getByRole("button", { name: "ลงชื่อเตะบอล", exact: true }).click();
    await page.getByRole("button", { name: "ยืนยันการลงชื่อ 1 คน" }).click();
    await expect(page.getByRole("button", { name: "จัดการการลงชื่อ" })).toBeVisible();
    await page.context().clearCookies();
    await page.goto("/");
    await page.getByLabel("ชื่อผู้ใช้", { exact: true }).fill(handle.toLowerCase());
    await page.getByLabel("รหัสผ่าน", { exact: true }).fill("wrong-password");
    await page.getByRole("button", { name: "เข้าสู่ระบบด้วยชื่อผู้ใช้" }).click();
    await expect(page.locator("form").getByRole("alert")).toContainText("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง");
    await page.getByLabel("ชื่อผู้ใช้", { exact: true }).fill(handle.toUpperCase());
    await page.getByLabel("รหัสผ่าน", { exact: true }).fill(password);
    await page.getByRole("button", { name: "เข้าสู่ระบบด้วยชื่อผู้ใช้" }).click();
    await expect(page.getByRole("button", { name: "จัดการการลงชื่อ" })).toBeVisible();
  } finally {
    await adminContext.close();
  }
});
