"use server";
import { redirect } from "next/navigation";
import { memberApi } from "@/lib/membership";

export async function openRegistration(_previous: string, form: FormData) {
  const date = String(form.get("date") ?? "");
  const start = date + "T" + form.get("start") + ":00+07:00";
  const end = date + "T" + form.get("end") + ":00+07:00";
  const minutes = (Date.parse(end) - Date.parse(start)) / 60000;
  if (!Number.isFinite(minutes) || minutes <= 0) return "เวลาจบต้องอยู่หลังเวลาเริ่ม";
  const res = await memberApi(
    "booking/open-registration",
    {
      field: form.get("field"),
      start_at: start,
      minutes,
      booking_status: form.get("booking_status"),
    },
    "POST",
  );
  if (res.status === 422) return "เลือกช่วงเวลาในอนาคต วันเสาร์หรืออาทิตย์ 12:00–18:00 น.";
  if (res.status === 409) return "มีนัดหรืองานจองอยู่แล้ว กรุณาตรวจสอบหน้าจองสนามอีกครั้ง";
  if (!res.ok) return "เปิดรับลงชื่อไม่สำเร็จ กรุณาตรวจสอบสิทธิ์และลองอีกครั้ง";
  const { id } = await res.json();
  redirect("/?sid=" + encodeURIComponent(id));
}

export async function bookingAction(form: FormData) {
  const get = (name: string) => String(form.get(name) ?? "");
  const uuid = /^[a-f0-9-]{36}$/i;
  const sid = get("session");
  const task = get("task");
  const view = get("view");
  const sessionQuery = "&sid=" + encodeURIComponent(sid);
  const back =
    "/?view=" + (["booking", "tasks", "center"].includes(view) ? view : "tasks") + sessionQuery;
  if (!uuid.test(sid) || (task && !uuid.test(task))) redirect(back + "&error=update");
  let path = "booking/" + sid;
  let body;
  switch (get("action")) {
    case "propose":
      path += "/candidates";
      body = {
        field: get("field"),
        start_at: get("start") + ":00+07:00",
        minutes: Number(get("minutes")),
      };
      break;
    case "confirm-proposal":
      if (!uuid.test(get("candidate"))) redirect(back + "&error=update");
      path += "/confirm-proposal/" + get("candidate");
      break;
    case "keep":
      path += "/keep";
      body = { key: get("decision") };
      break;
    case "create":
      path += "/tasks";
      body = {
        candidate: get("candidate") || null,
        decision_key: get("decision") || null,
        prior_booking: get("prior") || null,
      };
      break;
    default:
      if (!task) redirect(back + "&error=update");
      path += "/tasks/" + task;
      body = {
        action: get("action"),
        revision: Number(get("revision")),
        assignee: get("assignee") || null,
        note: get("note"),
        offered: ["alternative", "reported_confirmed"].includes(get("action"))
          ? {
              field: get("field"),
              start_at: get("start") + ":00+07:00",
              minutes: Number(get("minutes")),
            }
          : null,
        released: form.has("released"),
      };
  }
  const res = await memberApi(path, body, "POST");
  redirect(
    res.ok
      ? get("action") === "create"
        ? "/?view=tasks" + sessionQuery
        : back
      : back + "&error=" + (res.status === 409 ? "stale" : "update"),
  );
}
