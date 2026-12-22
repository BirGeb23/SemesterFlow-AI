import Link from "next/link";
import { Brand } from "../components/brand";
import { SystemStatus } from "../components/system-status";

export default function Home() {
  return (
    <>
      <Brand />{" "}
      <main className="mx-auto flex w-full max-w-[660px] flex-1 flex-col justify-center px-5 pt-6 pb-20">
        <section
          className="panel overflow-hidden rounded-3xl bg-white"
          aria-labelledby="title"
        >
          <div className="landscape" aria-hidden="true" />
          <SystemStatus />
        </section>
        <nav
          aria-label="Local account"
          className="flex justify-center gap-6 mt-6 text-[#5140b5] font-semibold"
        >
          <Link href="/login">Sign in</Link>
          <Link href="/register">Create account</Link>
          <Link href="/account">Preferences</Link>
        </nav>
        <p className="mt-6 text-center text-sm text-[#68677c]">
          SemesterFlow AI{" "}
          <span aria-hidden="true" className="mx-1">
            ·
          </span>{" "}
          Academic planning and recovery
        </p>
      </main>
    </>
  );
}
