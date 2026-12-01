"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { apiRequest } from "@/lib/api";
import type { BillingConfig } from "@/lib/billing";
import { plusCta } from "@/lib/plans";
export function BillingUpgradeLink() {
  const [enabled, setEnabled] = useState(false);
  useEffect(() => {
    let active = true;
    void apiRequest<BillingConfig>("/api/billing/config")
      .then((data) => {
        if (active) setEnabled(data.enabled);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  return (
    <Link className="button button-secondary" href="/checkout">
      {enabled ? `${plusCta} · test mode` : "Plus coming soon →"}
    </Link>
  );
}
