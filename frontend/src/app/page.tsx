import { ShieldCheck, ChevronRight } from "lucide-react";
import Link from "./navigation-link";
import { connection } from "next/server";
import { Suspense } from "react";
import { saveName, updateMember, reviewMember } from "./actions";
import { memberApi, type Member, type Status } from "@/lib/membership";
import { AccountQueries, NotificationCenter } from "./notification-center";
import { DeviceLifecycle, DeviceSettings, LogoutButton } from "./device";
import LoginScreen from "./login-screen";
import BottomNavigation from "./bottom-navigation";
import BookingCenter from "./booking-center";
import Matchday from "./matchday";
import { appName } from "./brand";
import "./membership.css";

const labels: Record<Status, string> = {
  PENDING: "รออนุมัติสมาชิก",
  APPROVED: "อนุมัติแล้ว",
  REJECTED: "คำขอไม่ได้รับอนุมัติ",
  SUSPENDED: "สมาชิกถูกระงับ",
};
const errors: Record<string, string> = {
  login: "เข้าสู่ระบบไม่สำเร็จ กรุณาลองอีกครั้ง",
  config: "ยังไม่ได้ตั้งค่าการเข้าสู่ระบบ",
  update: "บันทึกไม่สำเร็จ กรุณาตรวจสอบสิทธิ์และลองใหม่",
  last: "ต้องมีผู้ดูแลที่ได้รับอนุมัติอย่างน้อยหนึ่งคน",
  logout: "ออกจากระบบไม่สำเร็จ",
};
async function Screen({ searchParams }: PageProps<"/">) {
  await connection();
  const query = await searchParams;
  const configured =
    process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  const response = configured ? await memberApi("me") : null;
  const user: Member | null = response?.ok ? await response.json() : null;
  const unavailable = response && !response.ok && response.status !== 401;
  return (
    <AccountQueries
      key={
        user ? [user.id, user.membership_status, user.role, user.is_avatar].join("/") : "signed-out"
      }
    >
      {!unavailable && <DeviceLifecycle owner={user?.id ?? null} />}
      {await contentFor(user, query, Boolean(unavailable))}
    </AccountQueries>
  );
}
async function contentFor(
  user: Member | null,
  query: Awaited<PageProps<"/">["searchParams"]>,
  unavailable: boolean,
) {
  if (user?.membership_status === "APPROVED" && !query.view && !query.error)
    return (
      <>
        <Matchday
          displayName={user.display_name}
          sid={typeof query.sid === "string" ? query.sid : undefined}
        />
        <BottomNavigation current="home" />
      </>
    );
  if (
    user?.membership_status === "APPROVED" &&
    typeof query.view === "string" &&
    ((user.role === "ADMIN" && ["center", "booking", "tasks"].includes(query.view)) ||
      (user.is_avatar && query.view === "tasks"))
  ) {
    return (
      <BookingCenter
        sid={typeof query.sid === "string" ? query.sid : undefined}
        user={user}
        view={query.view}
        error={Boolean(query.error)}
      />
    );
  }
  let title: string;
  let screen: string;
  let content;
  if (unavailable) {
    screen = "unavailable";
    title = "เชื่อมต่อบริการสมาชิกไม่ได้";
    content = (
      <form action="/" method="get">
        <button>ลองอีกครั้ง</button>
      </form>
    );
  } else if (!user) {
    return (
      <LoginScreen
        error={query.error ? errors[String(query.error)] || "กรุณาลองอีกครั้ง" : undefined}
      />
    );
  } else if (user.membership_status !== "APPROVED") {
    screen = "status";
    title = labels[user.membership_status];
    content = (
      <>
        <p>
          {user.membership_status === "PENDING"
            ? "ผู้จัดกำลังตรวจสอบบัญชีของคุณ เมื่ออนุมัติแล้วจะสามารถลงชื่อได้"
            : "ติดต่อผู้จัดหากต้องการสอบถามสถานะ"}
        </p>
        <span className="status-label">
          {user.membership_status === "PENDING" ? "กำลังรอตรวจสอบ" : title}
        </span>
        <form action="/" method="get">
          <button className="secondary">ตรวจสอบสถานะอีกครั้ง</button>
        </form>
      </>
    );
  } else if (query.view === "notifications") {
    screen = "notifications";
    title = "การแจ้งเตือน";
    content = <NotificationCenter />;
  } else if (query.view === "members" && user.role === "ADMIN") {
    screen = "members";
    title = "สมาชิก";
    const res = await memberApi("admin/members");
    const members: Member[] = res.ok ? await res.json() : [];
    content = (
      <>
        {!res.ok && <p role="alert">โหลดสมาชิกไม่สำเร็จ</p>}
        {res.ok && (
          <>
            <h2>คำขอเข้าร่วมกลุ่ม</h2>
            {members
              .filter((m) => m.membership_status === "PENDING")
              .map((m) => (
                <form className="request-card" action={reviewMember} key={m.id}>
                  <div className="member-line">
                    <span className="initial">{m.display_name.slice(0, 1)}</span>
                    <div>
                      <strong>{m.display_name}</strong>
                      <small>สมัครผ่าน Facebook</small>
                    </div>
                  </div>
                  <input type="hidden" name="id" value={m.id} />
                  <div className="review-actions">
                    <button className="secondary" name="decision" value="REJECTED">
                      ไม่อนุมัติ
                    </button>
                    <button name="decision" value="APPROVED">
                      อนุมัติสมาชิก
                    </button>
                  </div>
                </form>
              ))}
            {!members.some((m) => m.membership_status === "PENDING") && <p>ไม่มีคำขอรออนุมัติ</p>}
            <h2>จัดการสมาชิกและอวตาร</h2>
          </>
        )}
        <div className="member-list">
          {members.map((m) => (
            <details key={m.id}>
              <summary className="member-line">
                <span className="initial">{m.display_name.slice(0, 1)}</span>
                <strong>{m.display_name}</strong>
                <small>{m.is_avatar ? "อวตาร" : labels[m.membership_status]}</small>
                <ChevronRight size={16} />
              </summary>
              <form action={updateMember}>
                <small>{m.id}</small>
                <input type="hidden" name="id" value={m.id} />
                <label>
                  สถานะ
                  <select name="status" defaultValue={m.membership_status}>
                    {Object.entries(labels).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  บทบาท
                  <select name="role" defaultValue={m.role}>
                    <option value="PLAYER">ผู้เล่น</option>
                    <option value="ADMIN">ผู้ดูแล</option>
                  </select>
                </label>
                <label>
                  <input type="checkbox" name="avatar" defaultChecked={m.is_avatar} />{" "}
                  รับมอบหมายโทรสนาม
                </label>
                <button>บันทึกสมาชิก</button>
              </form>
            </details>
          ))}
        </div>
      </>
    );
  } else {
    screen = "profile";
    title = "โปรไฟล์ของฉัน";
    content = (
      <>
        <div className="profile-identity">
          <span className="initial">{user.display_name.slice(0, 1)}</span>
          <strong>{user.display_name}</strong>
          <small>สมาชิกที่ได้รับการอนุมัติ</small>
        </div>
        {(user.role === "ADMIN" || user.is_avatar) && (
          <Link href={user.role === "ADMIN" ? "/?view=center" : "/?view=tasks"}>
            {user.role === "ADMIN" ? "Action Center" : "งานของฉัน"}
          </Link>
        )}
        <DeviceSettings uid={user.id} eligible={user.role === "ADMIN" || user.is_avatar} />
        <Link href="/?view=notifications">การแจ้งเตือน</Link>
        <form action={saveName}>
          <label>
            ชื่อที่แสดง
            <input name="name" defaultValue={user.display_name} required maxLength={80} />
          </label>
          <p className="linked">
            <ShieldCheck size={19} />
            เชื่อมต่อ Facebook แล้ว
          </p>
          <button>บันทึกโปรไฟล์</button>
        </form>
        {user.role === "ADMIN" && (
          <Link prefetch={false} href="/?view=members">
            จัดการสมาชิก
          </Link>
        )}
      </>
    );
  }
  return (
    <main className={`membership membership-${screen}`}>
      <header>
        <div className="member-top">
          <strong>{appName}.</strong>
          {user?.membership_status === "APPROVED" && (
            <span>{user.role === "ADMIN" ? "Admin" : user.is_avatar ? "Avatar" : "Player"}</span>
          )}
        </div>
        {screen === "status" && (
          <div className="shield">
            <ShieldCheck size={44} />
          </div>
        )}
        {["members", "profile", "notifications"].includes(screen) && (
          <>
            <small>
              {screen === "members"
                ? "คำขอและสิทธิ์การใช้งาน"
                : screen === "notifications"
                  ? "กิจกรรมของคุณ"
                  : "บัญชีและการตั้งค่า"}
            </small>
            <h1>{title}</h1>
          </>
        )}
      </header>
      <section>
        {!["members", "profile", "notifications"].includes(screen) && <h1>{title}</h1>}
        {query.error && <p role="alert">{errors[String(query.error)] || "กรุณาลองอีกครั้ง"}</p>}
        {content}
        {(user || unavailable) && screen !== "notifications" && <LogoutButton />}
      </section>
      {(user || unavailable) && <BottomNavigation current={screen} />}
    </main>
  );
}
export default function Home(props: PageProps<"/">) {
  return (
    <Suspense fallback={<p>กำลังโหลด…</p>}>
      <Screen {...props} />
    </Suspense>
  );
}
