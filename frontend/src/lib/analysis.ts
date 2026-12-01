import { apiRequest } from "./api";
export const TARGET_ROLES = [
  "Software Engineer",
  "Backend Engineer",
  "Frontend Engineer",
  "AI/ML Engineer",
  "Data Scientist",
  "Data Analyst",
  "DevOps Engineer",
  "Other",
] as const;
export const EXPERIENCE_LEVELS = [
  "Student / Fresher",
  "0–2 years",
  "2–5 years",
  "5+ years",
] as const;
export const ROAST_MODES = ["Constructive", "Brutal", "Nuclear 💀"] as const;
export const MAX_FILE_BYTES = 10 * 1024 * 1024;
export interface AnalysisOptions {
  target_role: (typeof TARGET_ROLES)[number];
  experience_level: (typeof EXPERIENCE_LEVELS)[number];
  job_description: string;
  roast_mode: (typeof ROAST_MODES)[number];
}
export interface ResumeTextBlock {
  id: string;
  text: string;
  page_number: number;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  page_width: number;
  page_height: number;
}
export interface Finding {
  id: string;
  section: string | null;
  category: string;
  title: string;
  severity: "info" | "improvement" | "warning" | "strength";
  finding_type: "DETERMINISTIC" | "AI_INTERPRETATION";
  verification_status:
    "VERIFIED" | "INTERPRETATION" | "NEEDS_USER_VERIFICATION";
  confidence: number;
  quote: string | null;
  page_number: number | null;
  bounding_box: Omit<ResumeTextBlock, "id" | "text" | "page_number"> | null;
  explanation: string;
  why_it_matters: string;
  suggestion: string;
  requires_user_verification: boolean;
  evidence_matched: boolean;
  evidence_match_score: number;
  evidence_match_method: string | null;
  evidence_block_ids: string[];
}
export interface RecruiterPoint {
  text: string;
  quote: string | null;
  page_number: number | null;
  source: string;
  finding_id: string | null;
}
export interface RecruiterView {
  heading: string;
  disclaimer: string;
  positioning: RecruiterPoint;
  strongest_evidence: RecruiterPoint[];
  top_concerns: RecruiterPoint[];
  missing_evidence: RecruiterPoint[];
  strongest_project: RecruiterPoint | null;
  differentiation: RecruiterPoint | null;
  immediately_clear: RecruiterPoint[];
  unclear: RecruiterPoint[];
  memorable: RecruiterPoint[];
  may_create_doubt: RecruiterPoint[];
  interview_questions: RecruiterPoint[];
}
export interface AnalysisResponse {
  recruiter_view?: RecruiterView | null;
  usage?: { counted: boolean; message: string; analysis_id?: string } | null;
  message: string;
  character_count: number;
  text_block_count: number;
  ai_enabled: boolean;
  ai_status: {
    state: "complete" | "unavailable" | "not_configured" | "filtered";
    warning: string | null;
    input_truncated: boolean;
  };
  verified_analysis: {
    rubric: RubricEvidence[];
    deterministic_findings: Finding[];
    ai_findings: Finding[];
  };
  scores: ScoreReport;
  jd_match: JDReport;
  options: AnalysisOptions;
  document: {
    page_count: number;
    full_text: string;
    coordinate_system: string;
    warnings: string[];
    pages: {
      page_number: number;
      width: number;
      height: number;
      rotation: number;
      text: string;
      blocks: ResumeTextBlock[];
    }[];
    links: {
      url: string;
      page_number: number;
      source: "text" | "pdf_link";
      block_id: string | null;
    }[];
  };
  analysis: {
    metrics: {
      page_count: number;
      word_count: number;
      bullet_count: number;
      quantified_bullet_count: number;
      quantified_bullet_ratio: number;
      project_count: number;
      experience_entry_count: number;
      skill_count: number;
      detected_sections: string[];
      detected_links: string[];
    };
    sections: {
      id: string;
      kind: string;
      heading: string | null;
      page_number: number;
      confidence: number;
      text: string;
      block_ids: string[];
    }[];
    contacts: {
      emails: string[];
      phones: string[];
      linkedin: string[];
      github: string[];
      portfolio_urls: string[];
    };
    dates: {
      text: string;
      section: string;
      page_number: number;
      expected: boolean;
    }[];
    findings: Finding[];
    limitations: string[];
  };
}
export function validateFile(file: File): string | null {
  if (
    !file.name.toLowerCase().endsWith(".pdf") ||
    !["", "application/pdf", "application/octet-stream"].includes(file.type)
  )
    return "Only PDF files are accepted.";
  if (file.size === 0) return "This file is empty. Select a text-based PDF.";
  if (file.size > MAX_FILE_BYTES) return "The PDF must be 10 MB or smaller.";
  return null;
}
export async function analyzeResume(
  file: File,
  options: AnalysisOptions,
  signal: AbortSignal,
  analysisId?: string,
  accessToken?: string | null,
): Promise<AnalysisResponse> {
  const form = new FormData();
  form.set("file", file);
  for (const [key, value] of Object.entries(options)) form.set(key, value);
  // Browser supplies the multipart boundary; never set Content-Type here.
  const response = await apiRequest<AnalysisResponse>("/api/resumes/analyze", {
    method: "POST",
    body: form,
    headers: analysisId ? { "Idempotency-Key": analysisId } : {},
    signal,
    accessToken,
  });
  if (
    !response?.scores?.cards ||
    !response.jd_match ||
    !response.verified_analysis?.ai_findings
  ) {
    throw new Error(
      "The backend returned an older results format. Install the same project update for both frontend and backend, then restart the backend.",
    );
  }
  return response;
}

export interface RubricEvidence {
  dimension: string;
  level: number;
  confidence: number;
  quote: string;
  rationale: string;
  page_number: number;
  verification_status: "INTERPRETATION";
}
export interface ScoreCard {
  key: string;
  label: string;
  value: number | null;
  source: string;
  formula: string;
  explanation: string;
  rubric_samples: number;
}
export interface ScoreReport {
  version: string;
  cards: ScoreCard[];
  assessed_weight: number;
  provisional: boolean;
  disclaimer: string;
}
export interface JDMatch {
  classification?:
    | "PRESENT_AND_EVIDENCED"
    | "PRESENT_WEAK_EVIDENCE"
    | "NOT_FOUND"
    | "INSUFFICIENT_INFORMATION";
  skill: string;
  priority: "required" | "preferred";
  status: "present_evidenced" | "present_weak" | "missing" | "insufficient";
  quote: string | null;
  page_number: number | null;
  explanation: string;
}
export interface JDReport {
  provided: boolean;
  job_title: string | null;
  required_skills: string[];
  preferred_skills: string[];
  required_technologies?: string[];
  preferred_technologies?: string[];
  important_phrases?: string[];
  semantic_notes?: Finding[];
  technologies: string[];
  experience_expectations: string[];
  responsibilities: string[];
  keywords: string[];
  matches: JDMatch[];
  scores: {
    key: string;
    label: string;
    value: number | null;
    formula: string;
    explanation: string;
  }[];
  findings: Finding[];
  interview_questions: string[];
  limitations: string[];
}
