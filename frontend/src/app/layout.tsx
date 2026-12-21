import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "Connection status · SemesterFlow AI",
  description: "Check the connection to your local SemesterFlow API.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
