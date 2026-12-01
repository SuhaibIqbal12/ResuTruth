import type { Metadata } from "next";
import { Eyebrow } from "@/components/ui";
import { UploadForm } from "@/components/upload-form";
export const metadata: Metadata = {
  title: "Analyze your resume — ResuTruth",
  description:
    "Upload a PDF and inspect its extracted evidence and deterministic resume checks.",
};
export default function AnalyzePage() {
  return (
    <main id="main" className="container analysis-page">
      <div className="analysis-header">
        <Eyebrow>YOUR RESUME / THE FACTS FIRST</Eyebrow>
        <h1>
          Let’s see what
          <br />
          <span>your resume says.</span>
        </h1>
        <p>
          Upload your PDF. We’ll extract the evidence, check the basics, and
          show you exactly what we found.
        </p>
      </div>
      <UploadForm />
    </main>
  );
}
