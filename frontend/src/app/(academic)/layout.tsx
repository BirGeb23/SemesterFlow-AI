"use client";
import { usePathname } from "next/navigation";
import { Brand } from "@/components/brand";
import { Workspace } from "@/components/academic/shared";
import "./workspace.css";
export default function Layout({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <>
      <Brand />
      <main className="desk">
        <nav aria-label="Academic">
          {["Workspace", "Schedule", "Courses", "Availability", "Account"].map(
            (name) => (
              <a
                key={name}
                href={"/" + name.toLowerCase()}
                aria-current={
                  path.startsWith("/" + name.toLowerCase()) ? "page" : undefined
                }
              >
                {name}
              </a>
            ),
          )}
        </nav>
        <Workspace>{children}</Workspace>
      </main>
    </>
  );
}
