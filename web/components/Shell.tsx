"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { day } from "@/lib/format";
import type { Meta } from "@/lib/types";
import { useSite } from "./Site";

const TABS = [["/", "Roles"], ["/market/", "Market"], ["/how/", "How it works"]] as const;
const LINKS = {
  portfolio: "https://carlosdmv7.github.io/personal-portfolio/",
  linkedin: "https://www.linkedin.com/in/carlos-de-manuel",
  code: "https://github.com/carlosdmv7/job-market-intelligence",
};

export function Shell({ meta, children }: { meta: Meta; children: ReactNode }) {
  const path = usePathname();
  const { href } = useSite();
  const current = path.startsWith("/role") ? "/" : path;
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <div className="wide">
          <Link className="name" href={href("/")}>Job Market Intelligence</Link>
          <nav aria-label="Pages">
            {TABS.map(([to, label]) => (
              <Link key={to} href={href(to)} aria-current={current === to ? "page" : undefined}>{label}</Link>
            ))}
          </nav>
        </div>
      </header>
      <main id="main" className="wide">{children}</main>
      <footer>
        <div className="wide">
          <p>
            Built by <a href={LINKS.portfolio}>Carlos De Manuel</a>, Data & Analytics Engineer.{" "}
            <a href={LINKS.linkedin}>LinkedIn</a> · <a href={LINKS.code}>Source code</a>
          </p>
          <p>Roles read on {day(meta.last_seen)}.</p>
        </div>
      </footer>
    </>
  );
}
