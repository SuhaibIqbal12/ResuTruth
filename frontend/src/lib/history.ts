export interface HistoryScore { key: string; value: number | null }
export interface HistoryFinding {
  category: string;
  severity: "info" | "improvement" | "warning" | "strength";
  verification_status: "VERIFIED" | "INTERPRETATION" | "NEEDS_USER_VERIFICATION";
  finding_type: "DETERMINISTIC" | "AI_INTERPRETATION";
  count: number;
  confidence: number;
  requires_user_verification: boolean;
}
export interface HistoryRecord {
  analysis_id: string;
  created_at: string;
  counted: boolean;
  plan: "free" | "plus";
  summary: {
    version: 1;
    target_role: string;
    experience_level: string;
    scores: HistoryScore[];
    assessed_weight: number;
    provisional: boolean;
    finding_summaries: HistoryFinding[];
    ai_status: string;
    jd_provided: boolean;
  };
}
export interface HistoryList { analyses: HistoryRecord[]; next_cursor: string | null }
export const historyLabels: Record<string, string> = {
  contact: "Contact details", format: "Resume structure", quantification: "Measurable evidence",
  action_verbs: "Action verbs", dates: "Date consistency", repetition: "Repetition",
  clarity: "Clarity", impact: "Impact", technical_depth: "Technical depth",
  project_quality: "Project quality", experience_descriptions: "Experience descriptions",
  skill_evidence: "Skill evidence", credibility: "Internal consistency", role_alignment: "Role alignment",
  recruiter_concerns: "Recruiter signals", interview_questions: "Interview preparation", jd_match: "JD Match",
  overall: "Overall", ats: "ATS", job_relevance: "Job Relevance",
};
