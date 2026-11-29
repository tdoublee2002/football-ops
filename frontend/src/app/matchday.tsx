"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { Match, Guest } from "@/lib/matchday";
import { readMatch, submitRegistration } from "./registration-actions";
import { useEffect, useRef, useState } from "react";
import {
  CircleCheck,
  Circle,
  CirclePlus,
  X,
  ChevronRight,
  Clock3,
  MapPin,
  UserRound,
} from "lucide-react";
import { appName } from "./brand";

import { InboxBell } from "./notification-center";
import ShareSession from "./share-session";
const statuses: Record<string, string> = {
  SEARCHING: "กำลังหาสนาม",
  REGISTRATION_OPEN: "เวลาที่เสนอ · ยังไม่ยืนยันสนาม",
  BOOKED: "รอยืนยันเวลาจอง",
  CANCELLED: "ยกเลิกนัด",
  IN_PROGRESS: "กำลังแข่งขัน",
  COMPLETED: "จบนัดแล้ว",
};
const dateFormat = new Intl.DateTimeFormat("th-TH", {
  timeZone: "Asia/Bangkok",
  weekday: "long",
  day: "numeric",
  month: "long",
});
const timeFormat = new Intl.DateTimeFormat("th-TH", {
  timeZone: "Asia/Bangkok",
  hour: "2-digit",
  minute: "2-digit",
});
export default function Home({ displayName, sid }: { displayName: string; sid?: string }) {
  const key = ["matchday", sid ?? "current"];
  const query = useQuery({
    queryKey: key,
    queryFn: () => readMatch(sid),
    refetchInterval: 30000,
    retry: false,
  });
  if (query.data && !query.isError)
    return <Session key={query.data.id} data={query.data} displayName={displayName} sid={sid} />;
  return (
    <main className="membership">
      <header>
        <div className="topline">
          {appName}.<InboxBell />
        </div>
      </header>
      <section>
        <h1>Matchday</h1>
        <p role="status">
          {query.isPending ? "กำลังโหลดนัด…" : query.isError ? "โหลดข้อมูลนัดไม่สำเร็จ" : "ยังไม่มีนัดเตะ"}
        </p>
        <button onClick={() => query.refetch()} disabled={query.isFetching}>
          ตรวจสอบอีกครั้ง
        </button>
      </section>
    </main>
  );
}
function Session({ data, displayName, sid }: { data: Match; displayName: string; sid?: string }) {
  const key = ["matchday", sid ?? "current"];
  const client = useQueryClient();
  const start = data.kickoff ? new Date(data.kickoff) : null;
  const end =
    start && data.duration_minutes
      ? new Date(start.getTime() + data.duration_minutes * 60000)
      : null;
  const match = {
    ...data,
    date: start ? dateFormat.format(start) : "รอกำหนดวัน",
    isoDate: data.kickoff ?? undefined,
    time: start
      ? timeFormat.format(start) + (end ? "–" + timeFormat.format(end) : "") + " น."
      : "รอกำหนดเวลา",
    capacity: 21,
  };
  const entries = data.participants;
  const owned = data.registration.participants;
  const count = entries.filter((p) => p.status === "CONFIRMED").length;
  const [self, setSelf] = useState(true),
    [guests, setGuests] = useState<Guest[]>([]);
  const [revision, setRevision] = useState(0),
    [operation, setOperation] = useState<"opening" | "saving" | null>(null),
    [toast, setToast] = useState(""),
    [notice, setNotice] = useState("");
  const pending = useRef(false),
    dialog = useRef<HTMLDialogElement>(null);
  const busy = operation !== null;
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 4500);
    return () => window.clearTimeout(timer);
  }, [toast]);
  const total = guests.length + Number(self);
  const originalSelf = owned.find((p) => p.is_self);
  const originalGuests = owned.filter((p) => !p.is_self);
  const added =
    Number(self && !originalSelf) +
    guests.filter((g) => !originalGuests.some((p) => p.id === g.id)).length;
  const retained = new Set(guests.map((g) => g.id));
  const kept = entries.filter((p) => !p.owned || (p.is_self ? self : retained.has(p.id)));
  const available = Math.max(0, 21 - kept.length);
  const waiting = Math.max(0, added - available);
  const trigger = !data.registration_open
    ? "ปิดรับลงชื่อ"
    : owned.length
      ? "จัดการการลงชื่อ"
      : "ลงชื่อเตะบอล";
  function draft(latest: Match) {
    const people = latest.registration.participants;
    setSelf(!people.length || people.some((p) => p.is_self));
    setGuests(people.filter((p) => !p.is_self).map(({ id, name }) => ({ id, name })));
    setRevision(latest.registration.revision);
  }
  async function refresh() {
    const latest = await client.fetchQuery({
      queryKey: key,
      queryFn: () => readMatch(sid),
      staleTime: 0,
    });
    return latest?.id === data.id ? latest : null;
  }
  async function openSheet() {
    if (pending.current) return;
    pending.current = true;
    setOperation("opening");
    setToast("");
    setNotice("");
    try {
      const latest = await refresh();
      if (latest?.registration_open) {
        draft(latest);
        dialog.current?.showModal();
      } else setNotice("ปิดรับลงชื่อแล้ว");
    } catch {
      setNotice("โหลดข้อมูลไม่สำเร็จ กรุณาลองอีกครั้ง");
    } finally {
      pending.current = false;
      setOperation(null);
    }
  }
  async function save() {
    if (pending.current) return;
    pending.current = true;
    setOperation("saving");
    setNotice("");
    try {
      const result = await submitRegistration(data.id, { revision, attending: self, guests });
      if ("match" in result) {
        client.setQueryData(key, result.match);
        dialog.current?.close();
        const people = result.match.registration.participants;
        const queued = people.filter((p) => p.status === "WAITLISTED");
        const confirmed = people.length - queued.length;
        const seats = [
          confirmed && `ตัวจริง ${confirmed} คน`,
          queued.length && `สำรอง ${queued.length} คน`,
        ]
          .filter(Boolean)
          .join(" · ");
        setToast(people.length ? `บันทึกแล้ว · ${seats}` : "ถอนชื่อแล้ว");
        void client.invalidateQueries({ queryKey: key });
        void client.invalidateQueries({ queryKey: ["notifications"] });
      } else if (result.error === "stale_registration" || result.error === "registration_closed") {
        const latest = await refresh();
        if (latest?.registration_open) {
          draft(latest);
          setNotice("รายการเปลี่ยนแปลงแล้ว กรุณาตรวจสอบข้อมูลล่าสุดก่อนยืนยัน");
        } else {
          dialog.current?.close();
          setNotice("ปิดรับลงชื่อแล้ว");
        }
      } else if (result.error === "forbidden") {
        setNotice("บัญชีนี้ไม่มีสิทธิ์แก้ไขรายชื่อแล้ว");
        await client.invalidateQueries({ queryKey: key });
      } else setNotice("บันทึกไม่สำเร็จ กรุณาตรวจสอบข้อมูลแล้วลองอีกครั้ง");
    } catch {
      setNotice("ยังยืนยันผลไม่ได้ กรุณาลองอีกครั้ง");
    } finally {
      pending.current = false;
      setOperation(null);
    }
  }
  const dirty =
    self !== Boolean(originalSelf) ||
    guests.length !== originalGuests.length ||
    guests.some((g) => originalGuests.find((p) => p.id === g.id)?.name !== g.name);
  return (
    <main className="matchday" id="home">
      <header className="hero">
        <div className="topline">
          <span className="wordmark">{appName}.</span>
          <InboxBell />
        </div>
        <div className="intro">
          <p lang="en">CALLING ALL EGOISTS</p>
          <h1 lang="en">Egoists.</h1>
          <p>ผู้ล่าประตูไม่ฝากความหวังไว้กับใคร</p>
        </div>
      </header>
      <div className="sheet">
        <section aria-labelledby="match-date">
          <div className="row eyebrow">
            <span className="status">
              {data.confirmed_booking && ["BOOKED", "REGISTRATION_OPEN"].includes(data.status)
                ? "จองสนามแล้ว"
                : statuses[data.status]}
            </span>
            <span>{match.field}</span>
          </div>
          <h2 id="match-date">
            <time dateTime={match.isoDate}>{match.date}</time>
          </h2>
          <p className="detail time">
            <Clock3 aria-hidden="true" />
            {match.time}
          </p>
          <p className="detail venue">
            <MapPin aria-hidden="true" />
            {match.venue}
          </p>
        </section>
        <section className="roster" aria-labelledby="roster-title">
          <div className="row">
            <h3 id="roster-title">ใครมาเตะบ้าง</h3>
            <p className="count">
              {count}
              <span>/{match.capacity}</span>
            </p>
          </div>
          <div className="row faces-row">
            <div className="faces" aria-hidden="true">
              {entries.slice(0, Math.min(count, 5)).map(({ id, name }) => (
                <span key={id}>{name[0]}</span>
              ))}
            </div>
            <button className="roster-link" popoverTarget="roster-preview">
              ดูรายชื่อ <ChevronRight size={15} />
            </button>
          </div>
          <progress max={match.capacity} value={count} aria-label="จำนวนผู้เล่นที่ลงชื่อ" />
          <p className="remaining">
            {count === match.capacity ? "ตัวจริงเต็มแล้ว" : `เหลืออีก ${match.capacity - count} ที่`}
          </p>
        </section>
        <div className="actions">
          <button
            className="join"
            onClick={openSheet}
            disabled={busy || !data.registration_open}
            aria-busy={operation === "opening"}
          >
            {operation === "opening" ? "กำลังโหลดรายชื่อ…" : trigger}
          </button>
        </div>
        <ShareSession sid={data.id} />
        {entries.length > count && (
          <p className="fixture-label">คิวสำรอง {entries.length - count} คน</p>
        )}
        {notice && (
          <p className="home-notice fixture-label" role="alert">
            {notice}
          </p>
        )}
        <div className="registration-toast" role="status" aria-atomic="true">
          {toast && <span>{toast}</span>}
        </div>
      </div>
      <dialog ref={dialog} className="registration" aria-labelledby="registration-title">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            save();
          }}
        >
          <header>
            <h2 id="registration-title">ใครมาเตะบ้าง?</h2>
            <button type="button" onClick={() => dialog.current?.close()} aria-label="ปิด">
              <X size={18} aria-hidden="true" />
            </button>
          </header>
          <fieldset className="registration-body" disabled={busy}>
            <p>
              {match.date} · {match.time}
            </p>
            <button
              className="profile-choice"
              type="button"
              aria-pressed={self}
              onClick={() => setSelf(!self)}
            >
              <span className="profile-avatar">
                <UserRound size={22} aria-hidden="true" />
              </span>
              <span>
                <strong>{displayName}</strong>
                <small>
                  {originalSelf?.waiting_position
                    ? `สำรองลำดับ ${originalSelf.waiting_position}`
                    : "ลงชื่อให้ตัวเอง"}
                </small>
              </span>
              {self ? (
                <CircleCheck size={20} aria-hidden="true" />
              ) : (
                <Circle size={20} aria-hidden="true" />
              )}
            </button>
            {guests.map((guest, i) => (
              <div className="guest-input" key={guest.id}>
                <label>
                  ชื่อเพื่อนคนที่ {i + 1}{" "}
                  {originalGuests.find((p) => p.id === guest.id)?.waiting_position &&
                    `· สำรองลำดับ ${originalGuests.find((p) => p.id === guest.id)?.waiting_position}`}
                  <input
                    maxLength={80}
                    required
                    pattern=".*\S.*"
                    value={guest.name}
                    onChange={(e) =>
                      setGuests(
                        guests.map((g) => (g.id === guest.id ? { ...g, name: e.target.value } : g)),
                      )
                    }
                  />
                </label>
                <button
                  type="button"
                  aria-label={`ลบเพื่อนคนที่ ${i + 1}`}
                  onClick={() => setGuests(guests.filter((g) => g.id !== guest.id))}
                >
                  ลบ
                </button>
              </div>
            ))}
            <button
              className="add-person"
              type="button"
              onClick={() => setGuests([...guests, { id: crypto.randomUUID(), name: "" }])}
            >
              <CirclePlus size={18} aria-hidden="true" /> เพิ่มเพื่อนที่พามาด้วย
            </button>
            {waiting > 0 && (
              <p role="status" className="capacity-note">
                ที่ว่าง {available} ที่ · ผู้ลงชื่อเพิ่ม {waiting} คนจะเข้าคิวสำรองตามลำดับ
              </p>
            )}
            {notice && <p role="alert">{notice}</p>}
          </fieldset>
          <footer>
            <p aria-live="polite">
              จำนวนผู้ลงชื่อ <strong>{total} คน</strong>
            </p>
            <button
              className="join"
              aria-busy={operation === "saving"}
              disabled={
                busy || !data.registration_open || !dirty || guests.some((g) => !g.name.trim())
              }
            >
              {operation === "saving"
                ? "กำลังบันทึก…"
                : owned.length
                  ? "ยืนยันการเปลี่ยนแปลง"
                  : `ยืนยันการลงชื่อ ${added} คน`}
            </button>
          </footer>
        </form>
      </dialog>
      <section
        popover="auto"
        id="roster-preview"
        aria-labelledby="names-title"
        className="preview-pop"
      >
        <h2 id="names-title">รายชื่อผู้เล่น · {count} คน</h2>
        <ol>
          {entries.slice(0, count).map((e) => (
            <li key={e.id}>
              {e.name}
              {e.sponsor_name ? " · เพื่อนของ" + (e.owned ? "คุณ" : e.sponsor_name) : ""}
            </li>
          ))}
        </ol>
        {entries.length > count && (
          <>
            <h3>คิวสำรอง</h3>
            <ol>
              {entries.slice(count).map((e) => (
                <li key={e.id}>
                  {e.name}
                  {e.sponsor_name ? " · เพื่อนของ" + (e.owned ? "คุณ" : e.sponsor_name) : ""}
                </li>
              ))}
            </ol>
          </>
        )}
        <button popoverTarget="roster-preview" popoverTargetAction="hide">
          ปิด
        </button>
      </section>
    </main>
  );
}
