"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Fields } from "../../../components/access";
import { api, ApiFailure, message } from "../../../lib/identity";

const labels = {
  daily_limit_minutes: "Daily study limit",
  minimum_session_minutes: "Shortest session",
  preferred_session_minutes: "Preferred session",
  maximum_session_minutes: "Longest session",
  break_minutes: "Required break",
};
type Preferences = Record<keyof typeof labels, number>;
type Account = { id: string; timezone: string; preferences: Preferences };
const keys = Object.keys(labels) as (keyof Preferences)[];
function leave() {
  window.location.replace("/login");
}

export default function AccountPage() {
  const [account, setAccount] = useState<Account>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const user = await (await api("me")).json();
        const preferences = await (await api("me/preferences")).json();
        if (active) setAccount({ ...user, preferences });
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiFailure && err.status === 401) leave();
        else setError(message(err));
      }
    }
    void load();
    function restored(e: PageTransitionEvent) {
      if (e.persisted) window.location.reload();
    }
    window.addEventListener("pageshow", restored);
    return () => {
      active = false;
      window.removeEventListener("pageshow", restored);
    };
  }, []);

  async function run(action: () => Promise<void>) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await action();
    } catch (err) {
      if (err instanceof ApiFailure && err.status === 401) leave();
      else setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    void run(async () => {
      switch (form.name) {
        case "timezone":
          await api("me", "PATCH", { timezone: data.get("timezone") });
          setNotice("Time zone saved.");
          break;
        case "preferences": {
          const values = Object.fromEntries(
            keys.map((k) => [k, Number(data.get(k))]),
          ) as Preferences;
          const {
            minimum_session_minutes: min,
            preferred_session_minutes: target,
            maximum_session_minutes: max,
            daily_limit_minutes: daily,
          } = values;
          if (min > target || target > max || max > daily) {
            setError(
              "Keep shortest, preferred and longest sessions in order and within the daily limit.",
            );
            return;
          }
          await api("me/preferences", "PATCH", values);
          setNotice("Preferences saved.");
          break;
        }
        case "delete": {
          const confirmation = data.get("confirmation");
          form.reset();
          if (confirmation !== "DELETE") {
            setError("Type DELETE to confirm.");
            return;
          }
          await api("auth/reauthenticate", "POST", {
            email: data.get("email"),
            password: data.get("password"),
          });
          const result = await api("me", "DELETE", { confirmation });
          setAccount(undefined);
          setNotice(
            result.status === 202
              ? "Access revoked. Deletion is pending and will retry automatically."
              : "Account deleted.",
          );
          break;
        }
      }
    });
  }
  return (
    <>
      <h1>My account</h1>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {!account ? (
        !notice && !error ? (
          <p role="status">Checking your session…</p>
        ) : (
          <a href="/login">Return to sign in</a>
        )
      ) : (
        <fieldset className="min-w-0" disabled={busy}>
          <p>Local test account · {account.id.slice(0, 8)}</p>
          <button
            type="button"
            onClick={() =>
              void run(async () => {
                await api("auth/logout", "POST", {});
                leave();
              })
            }
          >
            Sign out
          </button>
          <a href="/workspace" className="block my-4">
            Open academic workspace →
          </a>
          <section>
            <h2>Time zone</h2>
            <form method="post" name="timezone" onSubmit={submit}>
              <label>
                IANA time zone
                <input
                  name="timezone"
                  defaultValue={account.timezone}
                  required
                  maxLength={64}
                  placeholder="Africa/Addis_Ababa"
                />
              </label>
              <button>Save time zone</button>
            </form>
          </section>
          <section>
            <h2>Study preferences</h2>
            <p>
              All durations are in minutes. Keep room for sleep, breaks and
              essential commitments. You can study less than your daily limit.
            </p>
            <form method="post" name="preferences" onSubmit={submit}>
              <div className="grid gap-4 sm:grid-cols-2">
                {keys.map((k) => (
                  <label key={k}>
                    {labels[k]}
                    <input
                      type="number"
                      name={k}
                      required
                      min={1}
                      max={1440}
                      defaultValue={account.preferences[k]}
                    />
                  </label>
                ))}
              </div>
              <button>Save preferences</button>
            </form>
          </section>
          <details>
            <summary>Delete account</summary>
            <p>
              Permanently remove this account and its preferences and sign out
              on all devices. Confirm with your test credentials.
            </p>
            <form
              method="post"
              name="delete"
              autoComplete="off"
              onSubmit={submit}
            >
              <Fields />
              <label>
                Type DELETE to confirm
                <input required pattern="DELETE" name="confirmation" />
              </label>
              <button className="danger">Permanently delete account</button>
            </form>
          </details>
          {busy && <p role="status">Working…</p>}
        </fieldset>
      )}
    </>
  );
}
