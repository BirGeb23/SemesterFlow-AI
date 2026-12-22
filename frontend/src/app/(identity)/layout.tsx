import Link from "next/link";
import { Brand } from "../../components/brand";
import "./identity.css";
export const metadata = {
  title: "Local account · SemesterFlow AI",
  description: "Manage your synthetic account and study preferences.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <Brand />
      <main className="identity mx-auto w-full max-w-xl px-4 py-6">
        <div className="panel bg-white rounded-3xl overflow-hidden">
          <div className="landscape" aria-hidden="true" />
          <div className="p-6 sm:p-9">{children}</div>
        </div>
        <p className="my-6 text-center">
          <Link href="/">Check system status</Link>
        </p>
      </main>
    </>
  );
}
