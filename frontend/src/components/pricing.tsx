import Link from "next/link";
import { BillingUpgradeLink } from "./billing-upgrade-link";
import { Check } from "lucide-react";
import { planList, priceLabel, pricing } from "@/lib/plans";
export function Pricing() {
  return (
    <>
      <div className="pricing">
        {planList.map((plan) => (
          <article
            key={plan.id}
            className={`plan ${plan.id === "plus" ? "plus" : ""}`}
          >
            <span className="small-label">{plan.name}</span>
            <h3>
              {priceLabel(plan.price_monthly)}
              <span>/ month</span>
            </h3>
            <p>
              {plan.monthly_analyses} total successful full analyses per
              calendar month.
            </p>
            <ul>
              {plan.features.map((feature) => (
                <li key={feature}>
                  <Check size={16} />
                  {feature}
                </li>
              ))}
            </ul>
            {plan.available ? (
              <Link className="button button-secondary" href="/analyze">
                Start with Free →
              </Link>
            ) : (
              <BillingUpgradeLink />
            )}
          </article>
        ))}
      </div>
      <p className="pricing-note">
        Plus includes {pricing.plus.monthly_analyses} total analyses, not Free
        plus {pricing.plus.monthly_analyses}. Failed, cancelled, invalid, or
        AI-unavailable runs do not use credits. Calendar months use UTC.
        Razorpay test checkout is available only when configured; live payments
        are disabled.
      </p>
    </>
  );
}
