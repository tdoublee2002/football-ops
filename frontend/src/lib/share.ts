import type { Match } from "./matchday";

export function sessionMessage(match: Match, site: string) {
  const start = match.kickoff && new Date(match.kickoff);
  const fmt = (date: Date, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat("th-TH", { ...options, timeZone: "Asia/Bangkok" }).format(date);
  let schedule = "รอกำหนดวันและเวลา";
  if (start) {
    schedule =
      fmt(start, { weekday: "long", day: "numeric", month: "long", year: "numeric" }) +
      " " +
      fmt(start, { timeStyle: "short" });
    if (match.duration_minutes)
      schedule +=
        "–" + fmt(new Date(+start + match.duration_minutes * 60000), { timeStyle: "short" });
  }
  const status =
    match.status === "CANCELLED"
      ? "ยกเลิกนัดแล้ว"
      : match.confirmed_booking
        ? "ยืนยันการจองแล้ว"
        : match.kickoff
          ? "เวลาที่เสนอ · ยังไม่ยืนยันการจอง"
          : "กำลังหาสนาม";
  const roster = (status: "CONFIRMED" | "WAITLISTED") =>
    match.participants
      .filter((p) => p.status === status)
      .map((p, i) => i + 1 + ". " + p.name.replace(/\s+/g, " "));
  const players = roster("CONFIRMED"),
    waiting = roster("WAITLISTED");
  return [
    "⚽ นัดเตะบอลประจำสัปดาห์",
    "",
    schedule,
    [match.venue, match.field].filter(Boolean).join(" — "),
    status,
    "",
    "ผู้เล่น " + players.length + "/21 คน",
    ...players,
    ...(waiting.length ? ["", "คิวสำรอง", ...waiting] : []),
    "",
    "ลงชื่อหรือจัดการการลงชื่อ",
    new URL("/?sid=" + match.id, site).href,
  ].join("\n");
}
