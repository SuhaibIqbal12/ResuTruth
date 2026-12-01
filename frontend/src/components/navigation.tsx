"use client";
import { UsageMeter } from "./usage-meter";
import { useAuth } from "./auth-provider";
import Link from "next/link";
import { useState } from "react";
import { Flame, Menu, X, ArrowUpRight } from "lucide-react";
export function Navigation() {
  const auth = useAuth();
  const [open, setOpen] = useState(false);
  return (
    <header className="site-header">
      <div className="container nav">
        <Link href="/" className="brand" aria-label="ResuTruth home">
          <Flame size={25} fill="currentColor" />
          ResuTruth<span className="brand-dot">.</span>
        </Link>
        <button
          className="menu-toggle"
          onClick={() => setOpen(!open)}
          aria-expanded={open}
          aria-controls="nav-links"
          aria-label={open ? "Close navigation" : "Open navigation"}
        >
          {open ? <X /> : <Menu />}
        </button>
        <nav
          id="nav-links"
          className={open ? "nav-links open" : "nav-links"}
          aria-label="Main navigation"
        >
          {[
            ["How It Works", "/#how-it-works"],
            ["Features", "/#features"],
            ["Pricing", "/pricing"],
          ].map(([label, href]) => (
            <Link key={href} href={href} onClick={() => setOpen(false)}>
              {label}
            </Link>
          ))}
          {auth.session ? (
            <div className="account-menu">
              <span aria-live="polite">
                {auth.account
                  ? `${auth.account.plan.toUpperCase()} · ${auth.account.used} / ${auth.account.limit} analyses used`
                  : auth.error
                    ? "Account unavailable"
                    : "Checking account…"}
              </span>
              {auth.account && <UsageMeter used={auth.account.used} limit={auth.account.limit} />}
              <Link href="/dashboard" onClick={() => setOpen(false)}>Recent Analyses</Link>
              <Link href="/checkout">Billing</Link>
              <button type="button" onClick={() => void auth.signOut()}>
                Sign out
              </button>
            </div>
          ) : (
            <Link className="sign-in" href="/sign-in">
              Sign In <ArrowUpRight size={14} />
            </Link>
          )}
          <Link className="button button-primary nav-cta" href="/analyze" onClick={() => setOpen(false)}>Roast My Resume <ArrowUpRight size={14}/></Link>
        </nav>
      </div>
    </header>
  );
}
