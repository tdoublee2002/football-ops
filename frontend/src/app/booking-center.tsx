import BookingSubmit from "./booking-submit";
import OpenRegistration from "./open-registration";
import BookingRefresh from "./booking-refresh";
import Link from "./navigation-link";
import BottomNavigation from "./bottom-navigation";
import { memberApi, type Member } from "@/lib/membership";
import { appName } from "./brand";
import { bookingAction } from "./booking-actions";
import "./booking.css";

type Slot = { field: string; start_at: string; minutes: number };
type Choice = Slot & { id: string; available_until: string | null };
type Task = {
  id: string;
  kind: string;
  revision: number;
  status: string;
  assignee: string | null;
  assignee_name: string | null;
  note: string;
  review_reason: string | null;
  offer_state: string | null;
  offer: Slot | null;
  prior_start: string | null;
  prior_minutes: number | null;
  prior_field: string | null;
} & Partial<Slot>;
type Data = {
  can_open: boolean;
  manual_proposal: string | null;
  session: {
    id: string;
    venue: string;
    status: string;
    recommendation: {
      key: string;
      reason: string;
      target: number;
      count: number;
      choices: string[];
      critical: boolean;
      cutoff: string;
    } | null;
  };
  weeks: { id: string; week_key: string; current_match: boolean }[];
  alerts: { kind: string; created_at: string }[];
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
  CANCELLED: "ยุติงาน",
  FAILED: "ไม่สำเร็จ",
};
const reasons: Record<string, string> = {
  week_finished: "สิ้นสุดช่วงเวลาค้นหาสนามของสัปดาห์นี้",
  aligned: "จำนวนคนและเวลาจองลงตัว",
  admin_keep: "คงเวลาจองตามที่ผู้จัดเลือก",
  await_review: "รอทบทวนเวลาจอง",
  insufficient_count: "จำนวนผู้เล่นยังไม่ถึง 12 คน",
  suitable_slot: "พบช่วงเวลาที่เหมาะสำหรับจอง",
  no_slot: "ยังไม่พบช่วงเวลาที่เหมาะ",
  equal_candidates: "มีหลายช่วงเวลาที่เหมาะเท่ากัน",
  wednesday_cancel: "ติดต่อสนามด่วนเพื่อขอยกเลิก",
  missed_cutoff: "เลยเส้นตายแล้ว ให้ผู้จัดตรวจสอบเงื่อนไขกับสนาม",
  reduce_or_keep: "เลือกลดเวลาหรือคงการจองเดิม",
  approval_required: "รอผู้จัดตัดสินใจก่อนติดต่อสนาม",
  cross_day: "การย้ายวันต้องได้รับอนุมัติ",
  extend_first: "ขอต่อเวลาที่สนามเดิม",
  better_slot: "พบช่วงเวลาที่เหมาะกว่า",
  no_improvement: "ยังไม่มีช่วงเวลาที่ดีกว่า",
  inactive: "ปิดการประเมินนัด",
  kickoff: "ถึงเวลาเริ่มการแข่งขัน",
};
const criticalLabels: Record<string, string> = {
  urgent_cancel: "ทบทวนวันพุธ · ต้องติดต่อสนาม",
  reminder: "เตือนผู้จัด · งานยกเลิกยังไม่เสร็จ",
  urgent: "เร่งด่วน · ยังรอผลจากสนาม",
  final: "เตือนครั้งสุดท้ายก่อนเส้นตาย",
  missed_cutoff: "เลยเส้นตายเที่ยงคืน",
  contact_review: "สถานการณ์เปลี่ยนระหว่างติดต่อ",
  availability_unknown: "ยังตรวจสอบข้อมูลสนามไม่ได้",
  evaluation_deferred: "รอตรวจสอบข้อมูลสนามอีกครั้ง",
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
  sid,
}: {
  user: Member;
  view: string;
  error: boolean;
  sid?: string;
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
  const res = await memberApi("booking/current" + (sid ? "?sid=" + encodeURIComponent(sid) : ""));
  const data: Data | null = res.ok ? await res.json() : null;
  const rec = data?.session.recommendation;
  const choices = data?.candidates.filter((c) => !rec || rec.choices.includes(c.id)) ?? [];
  const sessionQuery = data ? "&sid=" + data.session.id : "";
  const tasks = data?.tasks.filter(active) ?? [];
  const manualSlot = data?.candidates.find((c) => c.id === data.manual_proposal);
  const hidden = (t?: Task) => (
    <>
      <input type="hidden" name="session" value={data?.session.id} />
      <input type="hidden" name="decision" value={rec?.key ?? ""} />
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
      <BookingRefresh />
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
          <>
            <p>ยังไม่มีนัดเตะ</p>
            {admin && view === "booking" && <OpenRegistration />}
          </>
        ) : (
          <>
            {data.weeks.length > 1 && (
              <nav aria-label="เลือกสัปดาห์">
                {data.weeks.map((w) => (
                  <Link key={w.id} href={"/?view=" + view + "&sid=" + w.id}>
                    {w.week_key}
                    {w.current_match ? " · นัดปัจจุบัน" : ""}　
                  </Link>
                ))}
              </nav>
            )}
            {rec && (
              <article className="op-card">
                <small>ผลประเมินล่าสุด</small>
                <h2>{reasons[rec.reason] ?? rec.reason}</h2>
                <p>
                  ยืนยัน {rec.count} คน{rec.target > 0 ? " · เป้าหมาย " + rec.target + " นาที" : ""}
                </p>
                {rec.critical && (
                  <p>
                    เส้นตายสนาม {date.format(new Date(rec.cutoff))} ·{" "}
                    {clock.format(new Date(rec.cutoff))} น.
                  </p>
                )}
                {admin && rec.reason === "reduce_or_keep" && (
                  <form action={bookingAction}>
                    {hidden()}
                    <BookingSubmit name="action" value="keep">
                      คงเวลาจองเดิม
                    </BookingSubmit>
                  </form>
                )}
              </article>
            )}
            {data.alerts
              .filter(
                (a) =>
                  criticalLabels[a.kind] &&
                  (!["urgent_cancel", "reminder", "urgent", "final", "missed_cutoff"].includes(
                    a.kind,
                  ) ||
                    (rec?.critical &&
                      (rec.reason !== "missed_cutoff" || a.kind === "missed_cutoff"))),
              )
              .slice(0, 4)
              .map((a) => (
                <p key={a.kind + a.created_at} role="status">
                  {criticalLabels[a.kind]} · {clock.format(new Date(a.created_at))} น.
                </p>
              ))}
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
                  <Link className="op-card" key={t.id} href={"/?view=tasks" + sessionQuery}>
                    <small>{statuses[t.status]}</small>
                    <h3>{kinds[t.kind]}</h3>
                    {t.assignee_name || "เลือกผู้รับผิดชอบ"} →
                  </Link>
                ))}
                {!tasks.length && <p>ไม่มีงานติดต่อสนามค้างอยู่</p>}
                <Link href={"/?view=booking" + sessionQuery}>ตรวจสอบการจองสนาม →</Link>
                <Link href="/?view=members">จัดการสมาชิก →</Link>
              </>
            )}
            {view === "booking" && (
              <>
                {data.can_open && <OpenRegistration />}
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
                {manualSlot && !tasks.length && !data.actual && (
                  <details className="op-card">
                    <summary>บันทึกผลยืนยันจากสนาม</summary>
                    <p>
                      {manualSlot.field} · {when(manualSlot.start_at, manualSlot.minutes)}
                    </p>
                    <form action={bookingAction}>
                      {hidden()}
                      <input type="hidden" name="candidate" value={manualSlot.id} />
                      <BookingSubmit name="action" value="confirm-proposal">
                        สนามยืนยันช่วงเวลานี้แล้ว
                      </BookingSubmit>
                    </form>
                  </details>
                )}
                <h2>ช่วงเวลาที่เสนอ</h2>
                {tasks.length > 0 && (
                  <Link href={"/?view=tasks" + sessionQuery}>มีงานติดต่อสนามอยู่ · ดูงาน →</Link>
                )}
                <form action={bookingAction}>
                  {hidden()}
                  <input type="hidden" name="prior" value={data.actual?.id ?? ""} />
                  {choices.map((c) => (
                    <label className="op-choice" key={c.id}>
                      <input required type="radio" name="candidate" value={c.id} />
                      <span>
                        {c.field}
                        <b>{when(c.start_at, c.minutes)}</b>
                        {c.available_until && (
                          <small>
                            ข้อมูลช่วงว่างใช้ถึง {clock.format(new Date(c.available_until))} น. ·
                            ตรวจซ้ำก่อนโทร
                          </small>
                        )}
                      </span>
                    </label>
                  ))}
                  {choices.length > 0 && (
                    <BookingSubmit name="action" value="create" disabled={!!tasks.length}>
                      เลือกช่วงเวลาและสร้างงาน
                    </BookingSubmit>
                  )}
                </form>
                {data.actual && (
                  <form action={bookingAction}>
                    {hidden()}
                    <input type="hidden" name="prior" value={data.actual.id} />
                    <BookingSubmit
                      className="secondary"
                      name="action"
                      value="create"
                      disabled={!!tasks.length}
                    >
                      สร้างงานขอยกเลิกการจอง
                    </BookingSubmit>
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
                    <BookingSubmit name="action" value="propose">
                      เพิ่มช่วงเวลา
                    </BookingSubmit>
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
                    {t.review_reason && active(t) && (
                      <p role="alert">
                        {reasons[t.review_reason] ?? "ข้อมูลการติดต่อเปลี่ยนแล้ว"} ·
                        ตรวจสอบกับผู้จัดก่อนติดต่อเพิ่มเติม
                      </p>
                    )}
                    {t.offer && (
                      <p>
                        ข้อมูลที่สนามแจ้ง · {t.offer.field} · {when(t.offer.start_at, t.offer.minutes)}
                      </p>
                    )}
                    {admin && t.status === "IN_PROGRESS" && t.offer_state === "alternative" && (
                      <form action={bookingAction}>
                        {hidden(t)}
                        <BookingSubmit name="action" value="approve_offer">
                          อนุมัติให้ติดต่ออีกครั้ง
                        </BookingSubmit>
                        <BookingSubmit className="secondary" name="action" value="reject_offer">
                          ไม่รับข้อเสนอ
                        </BookingSubmit>
                      </form>
                    )}
                    {admin &&
                      t.status === "IN_PROGRESS" &&
                      t.offer_state === "reported_confirmed" && (
                        <form action={bookingAction}>
                          {hidden(t)}
                          <label>
                            <input type="checkbox" name="released" /> ยืนยันการปล่อยช่วงเวลาเดิม
                            (กรณีย้ายสนามหรือเวลา)
                          </label>
                          <BookingSubmit name="action" value="reconcile">
                            บันทึกตามที่สนามยืนยันจริง
                          </BookingSubmit>
                        </form>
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
                        <BookingSubmit name="action" value="assign">
                          มอบหมายงาน
                        </BookingSubmit>
                      </form>
                    )}
                    {t.assignee === user.id && t.status === "ASSIGNED" && (
                      <form action={bookingAction}>
                        {hidden(t)}
                        <BookingSubmit name="action" value="start">
                          เริ่มติดต่อสนาม
                        </BookingSubmit>
                      </form>
                    )}
                    {t.assignee === user.id && t.status === "IN_PROGRESS" && !t.offer_state && (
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
                              ["ceased", "ยืนยันว่าเลิกติดต่อแล้ว"],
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
                        <BookingSubmit>บันทึกผลการติดต่อ</BookingSubmit>
                      </form>
                    )}
                    {t.assignee === user.id && t.status === "IN_PROGRESS" && !t.offer_state && (
                      <details>
                        <summary>สนามเสนอหรือยืนยันเวลาอื่น</summary>
                        <form action={bookingAction}>
                          {hidden(t)}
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
                            <input type="datetime-local" name="start" required />
                          </label>
                          <label>
                            ระยะเวลา (นาที)
                            <input type="number" name="minutes" min="1" max="1440" required />
                          </label>
                          <label>
                            หมายเหตุ
                            <input name="note" maxLength={500} />
                          </label>
                          <BookingSubmit name="action" value="alternative">
                            เสนอให้ Admin พิจารณา
                          </BookingSubmit>
                          <BookingSubmit
                            className="secondary"
                            name="action"
                            value="reported_confirmed"
                          >
                            แจ้งว่ามีการยืนยันจริงต่างจากคำขอ
                          </BookingSubmit>
                        </form>
                      </details>
                    )}
                  </article>
                ))}
              </>
            )}
          </>
        )}
      </section>
      <BottomNavigation current={view} sessionId={data?.session.id ?? sid} />
    </main>
  );
}
