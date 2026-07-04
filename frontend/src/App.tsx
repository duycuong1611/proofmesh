import { useEffect, useMemo, useState } from 'react'
import { proofMeshApi } from './api'
import type {
  ActionPlanItem,
  Analysis,
  GateStatus,
  Project,
  QualityGateItem,
  RequirementEvidence,
  RequirementStatus,
  RiskFinding,
} from './types'

const statusLabel: Record<RequirementStatus, string> = {
  verified: 'Verified',
  implemented: 'Implemented',
  needs_review: 'Needs review',
  missing: 'Missing',
}

const verdictLabel = {
  ready: 'Ready for review',
  review_required: 'Review required',
  blocked: 'Blocked',
} as const

const DEMO_PATH = '/workspace/examples/vulnerable-sample-app'

function scoreTone(score: number): string {
  if (score >= 80) return 'good'
  if (score >= 55) return 'warn'
  return 'bad'
}

function StatCard({ label, value, caption, tone = 'neutral' }: { label: string; value: string | number; caption: string; tone?: string }) {
  return (
    <article className={`stat-card ${tone}`}>
      <p>{label}</p>
      <strong>{value}</strong>
      <span>{caption}</span>
    </article>
  )
}

function RequirementCard({ requirement }: { requirement: RequirementEvidence }) {
  return (
    <article className="requirement-card">
      <div className="requirement-heading">
        <span className="requirement-code">{requirement.code}</span>
        <span className={`status status-${requirement.status}`}>{statusLabel[requirement.status]}</span>
      </div>
      <p className="requirement-statement">{requirement.statement}</p>
      <p className="requirement-reason">{requirement.status_reason}</p>
      <div className="evidence-counts" aria-label="Evidence summary">
        <span>Code <b>{requirement.implementation_count}</b></span>
        <span>Tests <b>{requirement.test_count}</b></span>
        <span>Infra <b>{requirement.infrastructure_count}</b></span>
        <span className={`confidence confidence-${requirement.confidence}`}>{requirement.confidence} confidence</span>
      </div>
      {requirement.evidence.length > 0 ? (
        <div className="evidence-links">
          {requirement.evidence.slice(0, 3).map((item, index) => (
            <div className="evidence-link" key={`${item.kind}-${item.path}-${item.line}-${index}`} title={item.reason}>
              <span className={`evidence-dot ${item.kind}`} />
              <code>{item.path}:{item.line}</code>
              <span>{item.kind} · {item.strength}</span>
            </div>
          ))}
        </div>
      ) : (
        <p className="empty-evidence">No credible static evidence found.</p>
      )}
    </article>
  )
}

function RiskCard({ finding }: { finding: RiskFinding }) {
  const location = finding.path ? `${finding.path}${finding.line ? `:${finding.line}` : ''}` : 'Repository-wide'
  return (
    <article className={`risk-card severity-${finding.severity}`}>
      <div className="risk-heading">
        <span className="severity-label">{finding.severity}</span>
        <code>{finding.rule_id}</code>
      </div>
      <h4>{finding.title}</h4>
      <p>{finding.description}</p>
      <small>{location}</small>
      {finding.remediation && <div className="remediation">Fix: {finding.remediation}</div>}
    </article>
  )
}

function GateRow({ gate }: { gate: QualityGateItem }) {
  return (
    <article className={`gate-row gate-${gate.status}`}>
      <div className="gate-heading">
        <span className={`gate-status gate-status-${gate.status}`}>{gate.status}</span>
        <h4>{gate.title}</h4>
      </div>
      <p>{gate.observed}</p>
      <small>{gate.recommendation}</small>
    </article>
  )
}

function ActionCard({ action }: { action: ActionPlanItem }) {
  return (
    <article className={`action-card action-${action.priority}`}>
      <div className="action-heading">
        <span>{action.priority}</span>
        <small>{action.kind.replace('_', ' ')}</small>
      </div>
      <h4>{action.title}</h4>
      <p>{action.description}</p>
      <code>{action.reference}</code>
    </article>
  )
}

export default function App() {
  const [projects, setProjects] = useState<Project[]>([])
  const [project, setProject] = useState<Project | null>(null)
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [name, setName] = useState('My Engineering Capstone')
  const [requirements, setRequirements] = useState(
    '1. Users can register and authenticate.\n2. The API must have automated tests.\n3. The application must run in Docker with health checks.',
  )
  const [sourcePath, setSourcePath] = useState(DEMO_PATH)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [activeSection, setActiveSection] = useState<'overview' | 'requirements' | 'reliability'>('overview')

  useEffect(() => {
    proofMeshApi.listProjects().then(setProjects).catch(() => {
      // A first-run API may not be running yet. The primary actions expose a readable error.
    })
  }, [])

  const findingsBySeverity = useMemo(() => {
    const findings = analysis?.result.risk_findings ?? []
    return {
      high: findings.filter((item) => item.severity === 'high').length,
      medium: findings.filter((item) => item.severity === 'medium').length,
      low: findings.filter((item) => item.severity === 'low').length,
    }
  }, [analysis])

  async function loadDemo() {
    setBusy(true)
    setError(null)
    try {
      const result = await proofMeshApi.createDemo()
      setProject(result.project)
      setAnalysis(result.analysis)
      setProjects((current) => [result.project, ...current.filter((item) => item.id !== result.project.id)])
      setActiveSection('overview')
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to load the demo.')
    } finally {
      setBusy(false)
    }
  }

  async function createAndAnalyze() {
    if (!name.trim() || !requirements.trim() || !sourcePath.trim()) {
      setError('Project name, requirements, and a workspace path are required.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const created = await proofMeshApi.createProject(name.trim(), requirements.trim())
      const result = await proofMeshApi.analyzeProject(created.id, sourcePath.trim())
      setProject(created)
      setAnalysis(result)
      setProjects((current) => [created, ...current.filter((item) => item.id !== created.id)])
      setActiveSection('overview')
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to analyze this project.')
    } finally {
      setBusy(false)
    }
  }

  const summary = analysis?.result.summary
  const qualityGate = analysis?.result.quality_gate
  const delta = analysis?.result.delta

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true"><span /></div>
          <div>
            <strong>ProofMesh</strong>
            <small>Engineering evidence</small>
          </div>
        </div>

        <nav aria-label="Dashboard sections">
          {(['overview', 'requirements', 'reliability'] as const).map((section) => (
            <button
              key={section}
              className={activeSection === section ? 'nav-item active' : 'nav-item'}
              onClick={() => setActiveSection(section)}
            >
              <span className="nav-icon">{section === 'overview' ? '◈' : section === 'requirements' ? '⌘' : '↯'}</span>
              {section[0].toUpperCase() + section.slice(1)}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <p>Evidence gate</p>
          <span>Verified requires direct code and direct test evidence.</span>
          {projects.length > 0 && <small>{projects.length} saved project{projects.length > 1 ? 's' : ''}</small>}
        </div>
      </aside>

      <section className="content-area">
        <header className="topbar">
          <div>
            <p className="eyebrow">CAPSTONE QUALITY WORKSPACE</p>
            <h1>{project?.name ?? 'Turn project claims into evidence'}</h1>
          </div>
          <div className="topbar-actions">
            {analysis && <a className="button report-link" href={proofMeshApi.reportUrl(analysis.id)}>Download report</a>}
            <button className="button secondary" onClick={loadDemo} disabled={busy}>
              {busy ? 'Analyzing…' : 'Load demo evidence'}
            </button>
          </div>
        </header>

        {error && <div className="error-banner" role="alert">{error}</div>}

        {!analysis ? (
          <section className="onboarding-panel">
            <div className="onboarding-copy">
              <p className="eyebrow">STATIC ANALYSIS · NO TARGET CODE EXECUTION</p>
              <h2>Show reviewers exactly what proves your software works.</h2>
              <p>
                Paste requirements, point to a repository mounted inside the configured workspace, and get a
                traceable map across code, tests, Docker assets, static risks, release gates, and reliability experiments.
              </p>
              <div className="pill-row">
                <span>Requirement traceability</span>
                <span>Release review gate</span>
                <span>Markdown report</span>
              </div>
            </div>
            <div className="setup-card">
              <div className="setup-card-header">
                <div>
                  <span className="dot-grid" />
                  <h3>Analyze a workspace</h3>
                </div>
                <span className="local-badge">LOCAL BOUNDARY</span>
              </div>
              <label>
                Project name
                <input value={name} onChange={(event) => setName(event.target.value)} maxLength={160} />
              </label>
              <label>
                Requirements / SRS excerpt
                <textarea value={requirements} onChange={(event) => setRequirements(event.target.value)} rows={5} maxLength={50000} />
              </label>
              <label>
                Workspace source path
                <input value={sourcePath} onChange={(event) => setSourcePath(event.target.value)} />
              </label>
              <p className="input-hint">In Docker, copy a repo under <code>./examples</code> then use <code>/workspace/examples/your-repo</code>.</p>
              <button className="button primary" onClick={createAndAnalyze} disabled={busy}>
                {busy ? 'Building evidence…' : 'Create project and analyze'}
              </button>
              <button className="text-button" onClick={loadDemo} disabled={busy}>Or inspect the intentional demo gaps →</button>
            </div>
          </section>
        ) : (
          <>
            <section className="score-grid">
              <StatCard label="Evidence score" value={`${summary!.evidence_score}/100`} caption={delta?.available ? delta.summary : 'Baseline static evidence score'} tone={scoreTone(summary!.evidence_score)} />
              <StatCard label="Requirement proof" value={`${summary!.requirements_verified}/${summary!.requirements_total}`} caption="Verified with direct code and test artifacts" tone="good" />
              <StatCard label="Repository signal" value={`${summary!.files_scanned} files`} caption={`${summary!.endpoints_detected} endpoints · ${summary!.test_files_detected} test files`} />
              <StatCard label="Risk findings" value={analysis.result.risk_findings.length} caption={`${findingsBySeverity.high} high · ${findingsBySeverity.medium} medium · ${findingsBySeverity.low} low`} tone={findingsBySeverity.high > 0 ? 'bad' : 'warn'} />
            </section>

            <div className="section-tabs">
              <button onClick={() => setActiveSection('overview')} className={activeSection === 'overview' ? 'selected' : ''}>Overview</button>
              <button onClick={() => setActiveSection('requirements')} className={activeSection === 'requirements' ? 'selected' : ''}>Evidence graph</button>
              <button onClick={() => setActiveSection('reliability')} className={activeSection === 'reliability' ? 'selected' : ''}>Reliability lab</button>
            </div>

            {activeSection === 'overview' && (
              <section className="dashboard-grid">
                <article className="panel evidence-overview">
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">TRACEABILITY</p>
                      <h2>Requirement evidence</h2>
                    </div>
                    <span className="panel-meta">{analysis.result.graph.nodes.length} nodes · {analysis.result.graph.edges.length} links</span>
                  </div>
                  <div className="requirement-list compact">
                    {analysis.result.requirements.slice(0, 4).map((item) => <RequirementCard key={item.code} requirement={item} />)}
                  </div>
                  {analysis.result.requirements.length > 4 && <button className="text-button inline" onClick={() => setActiveSection('requirements')}>View all requirements →</button>}
                </article>

                <article className="panel release-overview">
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">RELEASE REVIEW</p>
                      <h2>Evidence gate</h2>
                    </div>
                    <span className={`verdict verdict-${qualityGate!.verdict}`}>{verdictLabel[qualityGate!.verdict]}</span>
                  </div>
                  <p className="gate-summary">{qualityGate!.coverage_percent}% of requirements have direct code and test evidence.</p>
                  <div className="gate-list">
                    {qualityGate!.gates.map((gate) => <GateRow key={gate.id} gate={gate} />)}
                  </div>
                </article>

                <article className="panel risk-overview">
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">REVIEW QUEUE</p>
                      <h2>Static risks</h2>
                    </div>
                    <span className="panel-meta">Prioritize high first</span>
                  </div>
                  <div className="risk-list">
                    {analysis.result.risk_findings.slice(0, 4).map((item) => <RiskCard key={`${item.rule_id}-${item.path}-${item.line}`} finding={item} />)}
                    {analysis.result.risk_findings.length === 0 && <p className="empty-state">No static patterns matched in this scan.</p>}
                  </div>
                </article>

                <article className="panel action-overview">
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">NEXT BEST ACTIONS</p>
                      <h2>What to fix first</h2>
                    </div>
                  </div>
                  <div className="action-list">
                    {analysis.result.action_plan.map((item, index) => <ActionCard key={`${item.title}-${index}`} action={item} />)}
                  </div>
                </article>

                <article className="panel repository-overview">
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">REPOSITORY PROFILE</p>
                      <h2>What the scanner observed</h2>
                    </div>
                    <span className="fingerprint">{analysis.result.metadata.source_fingerprint}</span>
                  </div>
                  <dl className="repo-facts">
                    <div><dt>Workspace</dt><dd>{analysis.result.repository.root}</dd></div>
                    <div><dt>Languages</dt><dd>{Object.entries(analysis.result.repository.languages).map(([key, value]) => `${key} ${value}`).join(' · ') || 'None detected'}</dd></div>
                    <div><dt>Tests</dt><dd>{analysis.result.repository.tests.join(', ') || 'None detected'}</dd></div>
                    <div><dt>Compose services</dt><dd>{analysis.result.repository.compose_services.join(', ') || 'None detected'}</dd></div>
                    <div><dt>Dependency files</dt><dd>{analysis.result.repository.dependency_files.join(', ') || 'None detected'}</dd></div>
                    <div><dt>Environment variables</dt><dd>{analysis.result.repository.environment_variables.join(', ') || 'None detected'}</dd></div>
                  </dl>
                </article>
              </section>
            )}

            {activeSection === 'requirements' && (
              <section className="analysis-section">
                <div className="section-title-row">
                  <div>
                    <p className="eyebrow">EVIDENCE GRAPH</p>
                    <h2>Traceability, not a black box</h2>
                    <p>Every card states why the evidence is direct, contextual, incomplete, or missing. Review weak matches before treating them as proof.</p>
                  </div>
                  <div className="status-legend">
                    {(Object.keys(statusLabel) as RequirementStatus[]).map((key) => <span key={key} className={`legend-item status-${key}`}>{statusLabel[key]}</span>)}
                  </div>
                </div>
                <div className="requirement-list">
                  {analysis.result.requirements.map((item) => <RequirementCard key={item.code} requirement={item} />)}
                </div>
              </section>
            )}

            {activeSection === 'reliability' && (
              <section className="analysis-section">
                <div className="section-title-row">
                  <div>
                    <p className="eyebrow">STAGING-ONLY EXPERIMENTS</p>
                    <h2>Reliability plan</h2>
                    <p>These are proposed experiments. ProofMesh does not execute chaos tests against your target application in this release.</p>
                  </div>
                  <div className={`readiness-score ${scoreTone(summary!.reliability_readiness)}`}>
                    <span>Readiness</span><strong>{summary!.reliability_readiness}</strong>
                  </div>
                </div>
                <div className="reliability-grid">
                  {analysis.result.reliability_plan.map((item) => (
                    <article className="reliability-card" key={item.id}>
                      <span className="experiment-id">{item.id}</span>
                      <h3>{item.experiment}</h3>
                      <dl>
                        <div><dt>Blast radius</dt><dd>{item.blast_radius}</dd></div>
                        <div><dt>Procedure</dt><dd>{item.procedure}</dd></div>
                        <div><dt>Success signal</dt><dd>{item.success_signal}</dd></div>
                      </dl>
                    </article>
                  ))}
                </div>
              </section>
            )}

            <footer className="disclaimer">{analysis.result.disclaimer}</footer>
          </>
        )}
      </section>
    </main>
  )
}
