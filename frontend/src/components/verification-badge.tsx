import { ShieldCheck, MessageSquare, CircleHelp } from "lucide-react";
import type { Finding } from "@/lib/analysis";
export function VerificationBadge({ status }: { status: Finding["verification_status"] }) {
  const labels = { VERIFIED:"Verified", INTERPRETATION:"AI Interpretation", NEEDS_USER_VERIFICATION:"Needs Verification" };
  const Icon = status === "VERIFIED" ? ShieldCheck : status === "INTERPRETATION" ? MessageSquare : CircleHelp;
  return <span className={`verification-badge badge-${status.toLowerCase()}`}><Icon size={12}/>{labels[status]}</span>;
}
