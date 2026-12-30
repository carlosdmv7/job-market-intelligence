"use client";
import { usePathname } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { loadSite } from "@/lib/data";
import { EMPTY, fromQuery, positions, toQuery, type Search } from "@/lib/search";
import type { SiteData } from "@/lib/types";

const STORE = "jmi.search";

interface Ctx {
  data?: SiteData;
  failed: boolean;
  retry: () => void;
  search: Search;
  update: (part: Partial<Search>) => void;
  /** Same search on another page. */
  href: (path: string) => string;
}
const SiteContext = createContext<Ctx | null>(null);

export function useSite(): Ctx {
  const c = useContext(SiteContext);
  if (!c) throw new Error("useSite outside <Site>");
  return c;
}

export function useMine(catalogue?: SiteData["catalogue"]) {
  const { search } = useSite();
  return useMemo(() => (catalogue ? positions(search.skills, catalogue) : new Set<number>()), [search.skills, catalogue]);
}

/** The data and the visitor's search, shared by every page. */
export function Site({ children }: { children: ReactNode }) {
  const [data, setData] = useState<SiteData>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [search, setSearch] = useState<Search>(EMPTY);
  const ready = useRef(false);
  const path = usePathname();

  useEffect(() => {
    let live = true;
    setFailed(false);
    loadSite().then((d) => live && setData(d), () => live && setFailed(true));
    return () => { live = false; };
  }, [attempt]);

  // A link wins over what this browser remembers. Both are read after the first
  // render, which has to match the HTML that was built.
  useEffect(() => {
    const query = new URLSearchParams(window.location.search);
    query.delete("id");
    let saved = "";
    try { saved = localStorage.getItem(STORE) ?? ""; } catch { /* storage blocked: the address still works */ }
    setSearch(fromQuery(query.size ? query.toString() : saved));
    ready.current = true;
  }, []);

  const query = toQuery(search);
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (!ready.current) return;
    try { localStorage.setItem(STORE, query); } catch { /* as above */ }
    const id = new URLSearchParams(window.location.search).get("id");
    const next = new URLSearchParams(query);
    if (id) next.set("id", id);
    window.history.replaceState(null, "", `${window.location.pathname}${next.size ? `?${next}` : ""}${window.location.hash}`);
  }, [query, path]);

  const update = useCallback((part: Partial<Search>) => setSearch((s) => ({ ...s, ...part })), []);
  const href = useCallback((to: string) => {
    const [base, own] = to.split("?");
    const all = [own, query].filter(Boolean).join("&");
    return all ? `${base}?${all}` : to;
  }, [query]);

  const value = useMemo(
    () => ({ data, failed, retry: () => setAttempt((n) => n + 1), search, update, href }),
    [data, failed, search, update, href],
  );
  return <SiteContext value={value}>{children}</SiteContext>;
}

export function LoadFailed() {
  const { retry } = useSite();
  return (
    <p className="notice" role="alert">
      The roles could not be loaded. <button type="button" className="link" onClick={retry}>Try again</button>
    </p>
  );
}
