import Link from "next/link";
import { AnalysisHistory } from "@/components/analysis-history";
export const metadata = { title: "Saved analysis — ResuTruth" };
export default async function SavedAnalysisPage({ params }: { params: Promise<{ analysisId: string }> }) {
  const { analysisId } = await params;
  return <main id="main" className="container history-page"><Link className="history-back" href="/dashboard">← Recent Analyses</Link><div className="history-page-heading"><div><p className="eyebrow">SAVED SUMMARY / LESS PERSONAL DATA</p><h1>Your analysis<span>.</span></h1></div></div><AnalysisHistory analysisId={analysisId} /></main>;
}
