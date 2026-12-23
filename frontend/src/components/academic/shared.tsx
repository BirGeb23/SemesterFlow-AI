"use client";
import {
  createContext,
  useContext,
  useState,
  useRef,
  useEffect,
  type ReactNode,
} from "react";
import { api, ApiFailure, message } from "@/lib/identity";
import type { Data, Item } from "@/lib/academic";
const Context = createContext<{
  data: Data;
  refresh: () => Promise<void>;
} | null>(null);
export function useData() {
  const value = useContext(Context);
  if (!value) throw Error("Workspace unavailable");
  return value.data;
}
function failure(e: unknown) {
  if (e instanceof ApiFailure && e.status === 401)
    window.location.replace("/login");
  return message(e);
}
export async function read(path: string) {
  return (await api(path)).json();
}
async function load(): Promise<Data> {
  const [me, terms, courses, assignments] = await Promise.all(
    ["me", "terms", "courses", "assignments"].map(read),
  );
  return { me, terms, courses, assignments };
}
export function Workspace({ children }: { children: ReactNode }) {
  const [data, set] = useState<Data>(),
    [error, err] = useState(""),
    [notice, announce] = useState("");
  useEffect(() => {
    let live = true;
    load().then(
      (d) => {
        if (live) set(d);
      },
      (e) => {
        if (live) err(failure(e));
      },
    );
    function clear() {
      set(undefined);
    }
    function back(e: PageTransitionEvent) {
      if (e.persisted) location.reload();
    }
    window.addEventListener("pagehide", clear);
    window.addEventListener("pageshow", back);
    return () => {
      live = false;
      window.removeEventListener("pagehide", clear);
      window.removeEventListener("pageshow", back);
    };
  }, []);
  async function refresh() {
    try {
      const next = await load();
      if (next.me.id !== data?.me.id) {
        location.reload();
        return;
      }
      set(next);
      announce("Changes saved.");
    } catch (e) {
      err("Saved. " + failure(e));
    }
  }
  return (
    <>
      {error && (
        <p role="alert">
          {error}{" "}
          <button onClick={() => location.reload()}>Retry loading</button>
        </p>
      )}
      <p className="notice" role="status" onAnimationEnd={() => announce("")}>
        {notice}
      </p>
      {data ? (
        <Context.Provider value={{ data, refresh }}>
          {children}
        </Context.Provider>
      ) : (
        !error && <p role="status">Loading workspace…</p>
      )}
    </>
  );
}
type Props = {
  path: string;
  method?: string;
  label: string;
  values: (f: FormData) => object;
  children?: ReactNode;
  after?: () => void;
};
export function Editor({
  path,
  method = "POST",
  label,
  values,
  children,
  after,
}: Props) {
  const context = useContext(Context);
  const [error, err] = useState(""),
    [busy, save] = useState(false);
  const last = useRef<{ payload: string; key: string } | null>(null);
  return (
    <form
      autoComplete="off"
      method="post"
      onSubmit={async (e) => {
        e.preventDefault();
        if (busy) return;
        const form = e.currentTarget;
        let body;
        try {
          body = values(new FormData(form));
        } catch (e) {
          err(e instanceof Error ? e.message : "Check your input.");
          return;
        }
        const payload = JSON.stringify([path, body]);
        if (last.current?.payload !== payload)
          last.current = { payload, key: crypto.randomUUID() };
        save(true);
        err("");
        try {
          await api(path, method, body, last.current.key);
          last.current = null;
          if (method === "POST") form.reset();
          await context?.refresh();
          after?.();
        } catch (e) {
          err(failure(e));
        } finally {
          save(false);
        }
      }}
    >
      <fieldset disabled={busy}>
        {children}
        {error && (
          <p role="alert">
            {error}{" "}
            {error.includes("Reload") && (
              <button type="button" onClick={() => location.reload()}>
                Discard and reload
              </button>
            )}
          </p>
        )}
        <button type="submit">{busy ? "Saving…" : label}</button>
      </fieldset>
    </form>
  );
}
export function Title({ item, label }: { item?: Item; label: string }) {
  return (
    <label>
      {label}
      <input name="title" required maxLength={200} defaultValue={item?.title} />
    </label>
  );
}
export function Actions({
  item,
  path,
  ack = false,
}: {
  item: Item;
  path: string;
  ack?: boolean;
}) {
  const revision = item.revision;
  return (
    <div className="actions">
      <Editor
        path={path}
        method="PATCH"
        label={item.archived_at ? "Restore" : "Archive"}
        values={() => ({
          revision,
          archived: !item.archived_at,
          ...(ack ? { acknowledge: true } : {}),
        })}
      >
        {ack && (
          <label>
            <input type="checkbox" required /> Remove unfinished effort from
            active work
          </label>
        )}
      </Editor>
      <details>
        <summary>Delete permanently</summary>
        <Editor
          path={path}
          method="DELETE"
          label="Delete unused record"
          values={(f) => ({ revision, confirmation: f.get("confirmation") })}
        >
          <label>
            Type DELETE to confirm permanent removal
            <input name="confirmation" pattern="DELETE" required />
          </label>
        </Editor>
      </details>
    </div>
  );
}
