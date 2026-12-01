import Link from "next/link";
import { AnalysisHistory } from "@/components/analysis-history";
export const metadata = { title: "Recent Analyses — ResuTruth" };
export default function DashboardPage() {
  return <main id="main" className="container history-page"><div className="history-page-heading"><div><p className="eyebrow">YOUR PROGRESS / THE FACTS THAT MATTER</p><h1>Recent Analyses<span>.</span></h1><p>A little perspective on your resume journey.</p></div><Link className="button button-primary" href="/analyze">Analyze a resume</Link></div><AnalysisHistory /></main>;
}
