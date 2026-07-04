export type RequirementStatus = 'verified' | 'implemented' | 'needs_review' | 'missing'
export type GateStatus = 'pass' | 'warn' | 'fail'

export type EvidenceItem = {
  kind: 'code' | 'test' | 'infrastructure'
  path: string
  line: number
  excerpt: string
  matched_terms: string[]
  strength: 'direct' | 'contextual'
  reason: string
}

export type RequirementEvidence = {
  code: string
  statement: string
  keywords: string[]
  categories: string[]
  status: RequirementStatus
  confidence: 'high' | 'medium' | 'low'
  status_reason: string
  evidence: EvidenceItem[]
  implementation_count: number
  test_count: number
  infrastructure_count: number
}

export type RiskFinding = {
  rule_id: string
  severity: 'high' | 'medium' | 'low'
  title: string
  description: string
  path?: string | null
  line?: number | null
  excerpt?: string | null
  remediation?: string | null
}

export type ReliabilityPlan = {
  id: string
  experiment: string
  blast_radius: string
  procedure: string
  success_signal: string
}

export type QualityGateItem = {
  id: string
  title: string
  status: GateStatus
  observed: string
  recommendation: string
}

export type QualityGate = {
  verdict: 'ready' | 'review_required' | 'blocked'
  coverage_percent: number
  blockers: string[]
  gates: QualityGateItem[]
  disclaimer: string
}

export type ActionPlanItem = {
  priority: 'high' | 'medium' | 'low'
  kind: 'risk' | 'requirement' | 'test_gap' | 'review'
  title: string
  description: string
  reference: string
}

export type AnalysisDelta = {
  available: boolean
  trend: 'baseline' | 'improved' | 'degraded' | 'unchanged'
  evidence_score_change?: number
  verified_requirements_change?: number
  risk_findings_change?: number
  summary: string
}

export type AnalysisResult = {
  summary: {
    evidence_score: number
    requirements_score: number
    reliability_readiness: number
    requirements_total: number
    requirements_verified: number
    requirements_implemented: number
    requirements_missing: number
    files_scanned: number
    endpoints_detected: number
    test_files_detected: number
    scan_truncated: boolean
  }
  requirements: RequirementEvidence[]
  graph: {
    nodes: Array<{ id: string; label: string; type: string; status: string }>
    edges: Array<{ from: string; to: string; kind: string }>
    status_counts: Record<string, number>
  }
  repository: {
    root: string
    endpoints: Array<{ path: string; file: string; line: number }>
    tests: string[]
    compose_files: string[]
    dockerfiles: string[]
    compose_services: string[]
    environment_variables: string[]
    dependency_files: string[]
    lock_files: string[]
    languages: Record<string, number>
  }
  metadata: {
    scanner_version: string
    source_fingerprint: string
    scan_mode: string
  }
  risk_findings: RiskFinding[]
  quality_gate: QualityGate
  action_plan: ActionPlanItem[]
  reliability_plan: ReliabilityPlan[]
  delta: AnalysisDelta
  disclaimer: string
}

export type Project = {
  id: string
  name: string
  requirements_text: string
  source_path: string | null
  created_at: string
  updated_at: string
  latest_analysis_id: string | null
}

export type Analysis = {
  id: string
  project_id: string
  source_path: string
  created_at: string
  result: AnalysisResult
}

export type ProjectWithAnalysis = {
  project: Project
  analysis: Analysis
}
