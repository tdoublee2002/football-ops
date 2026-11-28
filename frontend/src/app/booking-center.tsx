import Link from "next/link";
import { CalendarDays, ClipboardList, LayoutGrid, UsersRound } from "lucide-react";
import { memberApi, type Member } from "@/lib/membership";
import { appName } from "./brand";
import { bookingAction } from "./booking-actions";
import "./booking.css";

type Slot = { field: string; start_at: string; minutes: number };
type Choice = Slot & { id: string };
type Task = {
  id: string;
  kind: string;
  revision: number;
  status: string;
  assignee: string | null;
  assignee_name: string | null;
  note: string;
  prior_start: string | null;
  prior_minutes: number | null;
  prior_field: string | null;
} & Partial<Slot>;
type Data = {
  session: { id: string; venue: string; status: string };
  players: number;
  pending_members: number | null;
  actual: Choice | null;
  candidates: Choice[];
  tasks: Task[];
  eligible: { id: string; display_name: string }[];
};
const kinds: Record<string, string> = {
  BOOK: "ขอจองสนาม",
  EXTEND: "ขอเพิ่มเวลาจอง",
  REDUCE: "ขอลดเวลาจอง",
  CHANGE_SLOT: "ขอเปลี่ยนช่วงเวลา",
  CANCEL: "ขอยกเลิกการจอง",
};
const statuses: Record<string, string> = {
  PENDING_ASSIGNMENT: "รอมอบหมาย",
  ASSIGNED: "มอบหมายแล้ว",
  IN_PROGRESS: "กำลังดำเนินการ",
  COMPLETED: "เสร็จแล้ว",
  FAILED: "ไม่สำเร็จ",
};
const clock = new Intl.DateTimeFormat("th-TH", {
  timeZone: "Asia/Bangkok",
  hour: "2-digit",
  minute: "2-digit",
});
const date = new Intl.DateTimeFormat("th-TH", {
  timeZone: "Asia/Bangkok",
  day: "numeric",
  month: "short",
});
function when(start: string, minutes: number) {
  const time = new Date(start);
  return (
    date.format(time) +
    " · " +
    clock.format(time) +
    "–" +
    clock.format(new Date(time.getTime() + minutes * 60000))
  );
}
function active(t: Task) {
  return ["PENDING_ASSIGNMENT", "ASSIGNED", "IN_PROGRESS"].includes(t.status);
}
export default async function BookingCenter({
  user,
  view,
  error,
}: {
  user: Member;
  view: string;
  error: boolean;
}) {
  const admin = user.role === "ADMIN";
  const title =
    view === "center"
      ? "Action Center"
      : view === "booking"
        ? "การจองสนาม"
        : admin
          ? "จัดการงาน"
          : "งานของฉัน";
  const res = await memberApi("booking/current");
  const data: Data | null = res.ok ? await res.json() : null;
  const tasks = data?.tasks.filter(active) ?? [];
  const hidden = (t?: Task) => (
    <>
      <input type="hidden" name="session" value={data?.session.id} />
      <input type="hidden" name="view" value={view} />
      {t && (
        <>
          <input type="hidden" name="task" value={t.id} />
          <input type="hidden" name="revision" value={t.revision} />
        </>
      )}
    </>
  );
  return (
    <main className="membership operations">
      <header>
        <div className="member-top">
          <strong>{appName}.</strong>
          <span>{admin ? "Admin" : "Avatar"}</span>
        </div>
        <small>{admin ? "จัดการงานของทีมประจำสัปดาห์" : "งานติดต่อสนามที่ได้รับมอบหมาย"}</small>
        <h1>{title}</h1>
      </header>
      <section>
        {error && <p role="alert">บันทึกไม่สำเร็จ โปรดตรวจข้อมูลและสถานะล่าสุดด้านล่าง</p>}
        {!res.ok ? (
          <p role="alert">
            โหลดข้อมูลงานไม่สำเร็จ <Link href={"/?view=" + view}>ลองอีกครั้ง</Link>
          </p>
        ) : !data ? (
          <p>ยังไม่มีนัดเตะ</p>
        ) : (
          <>
            {view === "center" && (
              <>
                <div className="op-stats">
                  <article>
                    ผู้เล่น<strong>{data.players}/21</strong>
                  </article>
                  <article>
                    งานค้าง<strong>{tasks.length}</strong>
                  </article>
                  <article>
                    รออนุมัติ<strong>{data.pending_members}</strong>
                  </article>
                </div>
                <h2>สิ่งที่ต้องดำเนินการ</h2>
                {tasks.map((t) => (
                  <Link className="op-card" key={t.id} href="/?view=tasks">
                    <small>{statuses[t.status]}</small>
                    <h3>{kinds[t.kind]}</h3>
                    {t.assignee_name || "เลือกผู้รับผิดชอบ"} →
                  </Link>
                ))}
                {!tasks.length && <p>ไม่มีงานติดต่อสนามค้างอยู่</p>}
                <Link href="/?view=booking">ตรวจสอบการจองสนาม →</Link>
                <Link href="/?view=members">จัดการสมาชิก →</Link>
              </>
            )}
            {view === "booking" && (
              <>
                <article className="op-card">
                  <small>เวลาที่สนามยืนยันแล้ว</small>
                  <h2>
                    {data.actual
                      ? when(data.actual.start_at, data.actual.minutes)
                      : "ยังไม่มีการจองที่ยืนยัน"}
                  </h2>
                  <p>
                    {data.session.venue}
                    {data.actual && " · " + data.actual.field}
                  </p>
                </article>
                <h2>ช่วงเวลาที่เสนอ</h2>
                {tasks.length > 0 && <Link href="/?view=tasks">มีงานติดต่อสนามอยู่ · ดูงาน →</Link>}
                <form action={bookingAction}>
                  {hidden()}
                  <input type="hidden" name="prior" value={data.actual?.id ?? ""} />
                  {data.candidates.map((c) => (
                    <label className="op-choice" key={c.id}>
                      <input required type="radio" name="candidate" value={c.id} />
                      <span>
                        {c.field}
                        <b>{when(c.start_at, c.minutes)}</b>
                      </span>
                    </label>
                  ))}
                  {data.candidates.length > 0 && (
                    <button name="action" value="create" disabled={!!tasks.length}>
                      เลือกช่วงเวลาและสร้างงาน
                    </button>
                  )}
                </form>
                {data.actual && (
                  <form action={bookingAction}>
                    {hidden()}
                    <input type="hidden" name="prior" value={data.actual.id} />
                    <button
                      className="secondary"
                      name="action"
                      value="create"
                      disabled={!!tasks.length}
                    >
                      สร้างงานขอยกเลิกการจอง
                    </button>
                  </form>
                )}
                <details>
                  <summary>เพิ่มช่วงเวลาที่เสนอ</summary>
                  <form action={bookingAction}>
                    {hidden()}
                    <label>
                      สนาม
                      <select name="field">
                        {["POLO 1", "POLO 2", "POLO 3", "POLO 4"].map((f) => (
                          <option key={f}>{f}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      วันและเวลาเริ่ม (กรุงเทพฯ)
                      <input required type="datetime-local" name="start" />
                    </label>
                    <label>
                      ระยะเวลา (นาที)
                      <input required type="number" min="1" max="1440" name="minutes" />
                    </label>
                    <button name="action" value="propose">
                      เพิ่มช่วงเวลา
                    </button>
                  </form>
                </details>
              </>
            )}
            {view === "tasks" && (
              <>
                {!data.tasks.length && <p>ยังไม่มีงานติดต่อสนาม</p>}
                {data.tasks.map((t) => (
                  <article className="op-card" key={t.id}>
                    <small>
                      {statuses[t.status]} · {t.assignee_name || "ยังไม่มอบหมาย"}
                    </small>
                    <h2>{kinds[t.kind]}</h2>
                    <p>{data.session.venue}</p>
                    {t.prior_start && (
                      <p>
                        เวลาจองเดิม{" "}
                        <b>
                          {t.prior_field} · {when(t.prior_start, t.prior_minutes!)}
                        </b>
                      </p>
                    )}
                    {t.start_at && (
                      <p>
                        เวลาที่ต้องการ{" "}
                        <b className="requested">
                          {t.field} · {when(t.start_at, t.minutes!)}
                        </b>
                      </p>
                    )}
                    {t.assignee === user.id && t.status === "ASSIGNED" && (
                      <aside className="call-brief">
                        <small>ข้อความสำหรับติดต่อสนาม</small>
                        <p>
                          {kinds[t.kind]} {t.field ?? t.prior_field}{" "}
                          {t.start_at
                            ? when(t.start_at, t.minutes!)
                            : t.prior_start && when(t.prior_start, t.prior_minutes!)}{" "}
                          ที่ {data.session.venue}
                        </p>
                      </aside>
                    )}
                    {t.note && <p>บันทึก · {t.note}</p>}
                    {admin && ["PENDING_ASSIGNMENT", "ASSIGNED"].includes(t.status) && (
                      <form action={bookingAction}>
                        {hidden(t)}
                        <label>
                          ผู้รับผิดชอบ
                          <select required name="assignee" defaultValue={t.assignee ?? ""}>
                            <option disabled value="">
                              เลือกผู้รับผิดชอบ
                            </option>
                            {data.eligible.map((u) => (
                              <option key={u.id} value={u.id}>
                                {u.display_name}
                              </option>
                            ))}
                          </select>
                        </label>
                        <button name="action" value="assign">
                          มอบหมายงาน
                        </button>
                      </form>
                    )}
                    {t.assignee === user.id && t.status === "ASSIGNED" && (
                      <form action={bookingAction}>
                        {hidden(t)}
                        <button name="action" value="start">
                          เริ่มติดต่อสนาม
                        </button>
                      </form>
                    )}
                    {t.assignee === user.id && t.status === "IN_PROGRESS" && (
                      <form action={bookingAction}>
                        {hidden(t)}
                        <h3>บันทึกผลการติดต่อ</h3>
                        <fieldset>
                          <legend className="sr-only">ผลจากสนาม</legend>
                          {(
                            [
                              [
                                "confirmed",
                                t.kind === "CANCEL"
                                  ? "สนามยืนยันการยกเลิกแล้ว"
                                  : "สนามยืนยันตรงตามสนามและเวลาที่ระบุ",
                              ],
                              ["failed", "สนามไม่สามารถดำเนินการได้"],
                              ["unreachable", "ยังติดต่อสนามไม่ได้"],
                            ] as const
                          ).map(([value, label]) => (
                            <label className="op-outcome" key={value}>
                              <input type="radio" name="action" value={value} required />
                              {label}
                            </label>
                          ))}
                        </fieldset>
                        {t.kind === "CHANGE_SLOT" && (
                          <label>
                            <input type="checkbox" name="released" /> สนามยืนยันการปล่อยช่วงเวลาเดิมแล้ว
                          </label>
                        )}
                        <label>
                          รายละเอียดเพิ่มเติม
                          <input name="note" maxLength={500} />
                        </label>
                        <button>บันทึกผลการติดต่อ</button>
                      </form>
                    )}
                  </article>
                ))}
              </>
            )}
          </>
        )}
        <Link href="/?view=profile">กลับไปโปรไฟล์</Link>
        {admin && (
          <nav className="dock" aria-label="เมนูผู้จัด">
            {(
              [
                ["center", "Action Center", LayoutGrid],
                ["booking", "การจองสนาม", CalendarDays],
                ["tasks", "จัดการงาน", ClipboardList],
                ["members", "สมาชิก", UsersRound],
              ] as const
            ).map(([id, label, Icon]) => (
              <Link
                key={id}
                href={"/?view=" + id}
                aria-label={label}
                aria-current={view === id ? "page" : undefined}
              >
                <Icon />
              </Link>
            ))}
          </nav>
        )}
      </section>
    </main>
  );
}
