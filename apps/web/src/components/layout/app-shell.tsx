"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import {
  Bookmark,
  Sparkles,
  History,
  Scale,
  FileCheck2,
  Building2,
  ChevronRight,
  LayoutDashboard,
  LogOut,
  Menu,
  Search,
  Settings,
  X,
  ArrowUpRight,
  ShieldCheck,
} from "lucide-react";
import { toast } from "sonner";
import { Brand } from "./brand";
import { api } from "@/lib/api";
import type { User } from "@/types/api";
const links = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/companies", label: "Company explorer", icon: Building2 },
  { href: "/watchlist", label: "Watchlist", icon: Bookmark },
  { href: "/research", label: "AI Research", icon: Sparkles },
  { href: "/research/history", label: "Research history", icon: History },
  { href: "/compare", label: "Company compare", icon: Scale },
  { href: "/reports", label: "Reports", icon: FileCheck2 },
  { href: "/settings", label: "Account settings", icon: Settings },
];
export function AppShell({
  user,
  children,
}: {
  user: User;
  children: React.ReactNode;
}) {
  const path = usePathname(),
    router = useRouter(),
    client = useQueryClient();
  const [open, setOpen] = useState(false),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [open]);
  const label =
    [...links]
      .sort((a, b) => b.href.length - a.href.length)
      .find((l) => path.startsWith(l.href))?.label || "Research workspace";
  async function logout() {
    setBusy(true);
    try {
      await api.logout();
      client.clear();
      router.replace("/login");
      router.refresh();
    } catch (e) {
      toast.error((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      {open && (
        <button
          className="nav-overlay"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside
        id="workspace-navigation"
        className={`sidebar ${open ? "sidebar-open" : ""}`}
      >
        <div className="sidebar-brand">
          <Brand href="/dashboard" />
          <button
            className="mobile-only icon-control"
            aria-label="Close navigation"
            onClick={() => setOpen(false)}
          >
            <X size={20} />
          </button>
        </div>
        <div className="workspace-label">
          <span className="workspace-avatar">
            {user.name.slice(0, 1).toUpperCase()}
          </span>
          <div>
            Personal workspace<small>Financial research</small>
          </div>
          <ChevronRight size={15} />
        </div>
        <span className="nav-section">WORKSPACE</span>
        <nav aria-label="Main navigation">
          {links.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              onClick={() => setOpen(false)}
              aria-current={
                (
                  href === "/research"
                    ? path === "/research" ||
                      /^\/research\/(?!history)/.test(path)
                    : path.startsWith(href)
                )
                  ? "page"
                  : undefined
              }
              className={
                (
                  href === "/research"
                    ? path === "/research" ||
                      /^\/research\/(?!history)/.test(path)
                    : path.startsWith(href)
                )
                  ? "nav-link active"
                  : "nav-link"
              }
            >
              <Icon size={18} />
              {label}
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="source-note">
            <ShieldCheck size={19} />
            <strong>Evidence comes first.</strong>
            <p>Reported financials. Original filings. A clearer perspective.</p>
            <a
              href="https://www.sec.gov/edgar/search/"
              target="_blank"
              rel="noreferrer"
            >
              Explore SEC EDGAR <ArrowUpRight size={13} />
            </a>
          </div>
          <div className="user-block">
            <span className="user-avatar">
              {user.name.slice(0, 1).toUpperCase()}
            </span>
            <div>
              <strong>{user.name}</strong>
              <small>Personal account</small>
            </div>
            <button
              className="icon-control"
              onClick={logout}
              disabled={busy}
              aria-label="Sign out"
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      <div className="workspace-main">
        <header className="topbar">
          <div className="breadcrumb">
            <button
              className="mobile-only icon-control"
              onClick={() => setOpen(true)}
              aria-label="Open navigation"
              aria-expanded={open}
              aria-controls="workspace-navigation"
            >
              <Menu size={21} />
            </button>
            <span className="desktop-only">Workspace</span>
            <ChevronRight className="desktop-only" size={13} />
            <strong>{label}</strong>
          </div>
          <Link
            href="/companies"
            className="header-search"
            aria-label="Find a company"
          >
            <Search size={16} />
            <span>Find a company</span>
            <span className="search-shortcut">↗</span>
          </Link>
          <Link
            href="/settings"
            className="header-avatar"
            aria-label="Account settings"
          >
            {user.name.slice(0, 1).toUpperCase()}
          </Link>
        </header>
        <main id="main-content" className="page-content">
          {children}
        </main>
        <footer className="app-footer">
          <span>FinScope · Financial intelligence, in focus.</span>
          <span>SEC EDGAR data · Not investment advice</span>
        </footer>
      </div>
    </div>
  );
}
