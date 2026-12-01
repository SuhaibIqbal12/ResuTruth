import Link from "next/link";
import type { Metadata } from "next";
import "./globals.css";
import "./design.css";
import { AuthProvider } from "@/components/auth-provider";
import { Navigation } from "@/components/navigation";
export const metadata: Metadata = {
  title: "ResuTruth — Your resume. The truth.",
  description:
    "Evidence-backed AI resume analysis that roasts what's weak, highlights what's strong, and proves why.",
};
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" data-scroll-behavior="smooth">
      <body>
        <Link className="skip-link" href="#main">
          Skip to content
        </Link>
        <AuthProvider>
          <Navigation />
          {children}
        </AuthProvider>
        <footer className="container footer">
          <Link className="brand" href="/">
            ResuTruth<span className="brand-dot">.</span>
          </Link>
          <p>A little heat. A lot of clarity. <Link href="/privacy">Privacy & retention</Link></p>
          <span>© {new Date().getFullYear()} ResuTruth · Early preview
            {process.env.NEXT_PUBLIC_SOURCE_URL && <> · <a href={process.env.NEXT_PUBLIC_SOURCE_URL} rel="noopener noreferrer" target="_blank">Source code (AGPLv3)</a></>}
          </span>
        </footer>
      </body>
    </html>
  );
}
