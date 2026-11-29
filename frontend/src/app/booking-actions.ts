"use server";
import { redirect } from "next/navigation";
import { memberApi } from "@/lib/membership";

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
