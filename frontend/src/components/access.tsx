"use client";
import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api, message } from "../lib/identity";

export function Fields({ register = false }: { register?: boolean }) {
  return (
    <>
      <label>
        Test email
        <input
          name="email"
          type="email"
          placeholder="sample@example.test"
          autoComplete="off"
          pattern={"[a-zA-Z0-9.+_\\-]{1,64}@example\\.test"}
          title="Use a synthetic address ending in @example.test"
          required
        />
      </label>
      <label>
        Password (12–128 characters)
        <input
          name="password"
          type="password"
          minLength={12}
          maxLength={128}
          autoComplete={register ? "new-password" : "off"}
          required
        />
      </label>
    </>
  );
}

export function Access({ register }: { register: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const title = register ? "Create account" : "Sign in";
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    setBusy(true);
    setError("");
    try {
      await api(
        register ? "auth/register" : "auth/login",
        "POST",
        Object.fromEntries(data),
      );
      window.location.replace("/account");
    } catch (err) {
      setError(message(err));
      setBusy(false);
    } finally {
      form.reset();
    }
  }
  return (
    <>
      <h1>{title}</h1>
      <p>
        Local testing only. Use an invented @example.test address and a unique
        throwaway password. Decline password saving.
      </p>
      <form method="post" onSubmit={submit} autoComplete="off">
        <Fields register={register} />
        {error && <p role="alert">{error}</p>}
        <button disabled={busy}>{busy ? "Verifying…" : title}</button>
      </form>
      <Link href={register ? "/login" : "/register"}>
        {register ? "Sign in instead" : "Create an account"}
      </Link>
    </>
  );
}
