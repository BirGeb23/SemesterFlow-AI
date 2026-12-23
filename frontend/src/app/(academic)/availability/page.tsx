"use client";
import Link from "next/link";
import { Editor, useData } from "@/components/academic/shared";
import type { Rule, Commitment } from "@/lib/academic";
const days = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];
function fields(r: Rule) {
  return {
    id: r.id,
    kind: r.kind,
    weekday: r.weekday,
    local_start: r.local_start,
    local_end: r.local_end,
    ends_next_day: r.ends_next_day,
    zone: r.zone,
    effective_from: r.effective_from,
    effective_until: r.effective_until,
  };
}
function Zone({ value }: { value: string }) {
  return (
    <label>
      IANA time zone
      <input required name="zone" maxLength={64} defaultValue={value} />
    </label>
  );
}
function Interval({ rule: r }: { rule?: Rule }) {
  const {
    me,
    availability: { revision, rules },
  } = useData();
  const others = rules.filter((x) => x !== r).map(fields);
  return (
    <>
      <Editor
        path="availability"
        method="PUT"
        label={r ? "Save interval" : "Add interval"}
        values={(f) => ({
          revision,
          rules: [
            ...others,
            {
              ...Object.fromEntries(f),
              id: r?.id,
              weekday: Number(f.get("weekday")),
              ends_next_day: f.has("ends_next_day"),
              effective_until: f.get("effective_until") || null,
            },
          ],
        })}
      >
        <label>
          Weekday
          <select name="weekday" defaultValue={r?.weekday}>
            {days.map((day, i) => (
              <option key={day} value={i}>
                {day}
              </option>
            ))}
          </select>
        </label>
        <label>
          Weekly activity
          <select name="kind" defaultValue={r?.kind}>
            {["available", "sleep", "essential", "break"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        <label>
          Local start
          <input
            type="time"
            name="local_start"
            required
            defaultValue={r?.local_start}
          />
        </label>
        <label>
          Local end
          <input
            type="time"
            name="local_end"
            required
            defaultValue={r?.local_end}
          />
        </label>
        <label>
          <input
            type="checkbox"
            name="ends_next_day"
            defaultChecked={r?.ends_next_day}
          />{" "}
          Ends next day
        </label>
        <Zone value={r?.zone ?? me.timezone} />
        <label>
          Effective from
          <input
            type="date"
            required
            name="effective_from"
            defaultValue={r?.effective_from}
          />
        </label>
        <label>
          Until (optional)
          <input
            type="date"
            name="effective_until"
            defaultValue={r?.effective_until ?? ""}
          />
        </label>
      </Editor>
      {r && (
        <Editor
          path="availability"
          method="PUT"
          label="Remove interval"
          values={() => ({ revision, rules: others })}
        >
          <label>
            <input type="checkbox" required /> Confirm removal
          </label>
        </Editor>
      )}
    </>
  );
}
function local(instant: string | undefined, zone: string) {
  if (!instant) return "";
  const parts = new Intl.DateTimeFormat("sv-SE", {
    timeZone: zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  return parts.format(new Date(instant)).replace(" ", "T");
}
function point(f: FormData, key: string) {
  const [day, clock] = String(f.get(key)).split("T");
  return {
    day,
    clock,
    zone: f.get("zone"),
    fold: f.get(key + "Fold") ? Number(f.get(key + "Fold")) : null,
  };
}
function EventForm({ item }: { item?: Commitment }) {
  const { me } = useData(),
    zone = item?.zone ?? me.timezone;
  const path = item ? "commitments/" + item.id : "commitments";
  return (
    <>
      <Editor
        path={path}
        method={item ? "PATCH" : "POST"}
        label={item ? "Save commitment" : "Add commitment"}
        values={(f) => ({
          revision: item?.revision,
          kind: f.get("kind"),
          start: point(f, "Start"),
          end: point(f, "End"),
        })}
      >
        <label>
          Protected time
          <select name="kind" defaultValue={item?.kind}>
            {["essential", "break", "unavailable"].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </label>
        {["Start", "End"].map((key) => (
          <div key={key}>
            <label>
              {key} date and time
              <input
                required
                type="datetime-local"
                name={key}
                defaultValue={local(
                  key === "Start" ? item?.starts_at : item?.ends_at,
                  zone,
                )}
              />
            </label>
            <label>
              {key} repeated hour
              <select name={key + "Fold"}>
                <option value="">Ask if ambiguous</option>
                <option value="0">First occurrence</option>
                <option value="1">Second occurrence</option>
              </select>
            </label>
          </div>
        ))}
        <Zone value={zone} />
      </Editor>
      {item && (
        <Editor
          path={path}
          method="DELETE"
          label="Remove commitment"
          values={() => ({ revision: item.revision, confirmation: "DELETE" })}
        >
          <label>
            <input required type="checkbox" /> Confirm removal
          </label>
        </Editor>
      )}
    </>
  );
}
export default function Availability() {
  const { availability, commitments, me } = useData();
  return (
    <>
      <h1>Availability</h1>
      <p>
        {me.daily_limit_minutes} min daily limit · {me.break_minutes} min
        required break · <Link href="/account">Edit preferences</Link>
      </p>
      {availability.warnings.map((w) => (
        <p key={w}>
          <strong>{w}</strong>
        </p>
      ))}
      <div className="columns">
        <div>
          <section>
            <h2>Weekly hours</h2>
            {!availability.rules.length && <p>No intervals yet.</p>}
            {days.map((day, i) =>
              availability.rules
                .filter((r) => r.weekday === i)
                .map((r) => (
                  <article key={r.id + r.revision}>
                    <strong>
                      {day} · {r.kind}
                    </strong>
                    <p>
                      {r.local_start.slice(0, 5)} – {r.local_end.slice(0, 5)}{" "}
                      {r.ends_next_day && "next day"} · {r.zone}
                    </p>
                    <p>
                      From {r.effective_from}{" "}
                      {r.effective_until && "through " + r.effective_until}
                    </p>
                    <details>
                      <summary>Edit interval</summary>
                      <Interval rule={r} />
                    </details>
                  </article>
                )),
            )}
          </section>
          <section>
            <h2>Dated commitments</h2>
            {!commitments.length && <p>No dated exceptions yet.</p>}
            {commitments.map((c) => (
              <article key={c.id + c.revision}>
                <strong>{c.kind}</strong>
                <p>
                  {local(c.starts_at, c.zone).replace("T", " ")} –{" "}
                  {local(c.ends_at, c.zone).replace("T", " ")} · {c.zone}
                </p>
                <details>
                  <summary>Edit commitment</summary>
                  <EventForm item={c} />
                </details>
              </article>
            ))}
            <details>
              <summary>New dated commitment</summary>
              <EventForm />
            </details>
          </section>
        </div>
        <section key={availability.revision}>
          <h2>New weekly interval</h2>
          <Interval />
        </section>
      </div>
    </>
  );
}
