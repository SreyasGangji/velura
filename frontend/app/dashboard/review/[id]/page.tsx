'use client'

import { useEffect, useState, useRef, useCallback } from 'react'
import { useParams } from 'next/navigation'
import { apiGet, apiPost } from '@/lib/api'
import styles from './review.module.css'

type Tab = 'resume' | 'coverletter'
type EditorMode = 'structured' | 'raw'

interface ExperienceEntry {
  company: string
  title: string
  bullets: string[]
}

interface ReviewData {
  job_id: string
  company: string
  job_title: string
  resume_tex: string
  coverletter_tex: string
  resume_pdf_url: string
  coverletter_pdf_url: string
  ats: {
    overall: number
    required_match: number
    nicetohave_match: number
    title_match: boolean
    experience_match: boolean
    required_found: string[]
    required_missing: string[]
    nicetohave_found: string[]
    checks: { label: string; pass: boolean }[]
  }
  job_fit?: {
    overall: number
    dimensions: { label: string; score: number; detail: string }[]
  }
  evaluation?: {
    fit_score: number
    grade: string
    cv_match: { requirement: string; proof_point: string; strength: string }[]
    gaps: { gap: string; severity: string; mitigation: string }[]
    personalization_hooks: string[]
  }
  keywords_required: string[]
  keywords_nice_to_have: string[]
  tailored_json?: {
    summary?: string
    experience?: ExperienceEntry[]
  }
}

function useDebounce<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return debounced
}

// ── LaTeX client-side utilities ───────────────────────────────────────────────

function escapeLaTeX(text: string): string {
  return text
    .replace(/(?<!\\)%/g, '\\%')
    .replace(/(?<!\\)&/g, '\\&')
    .replace(/~(\d)/g, '\\textasciitilde$1')
}

function injectSummaryIntoTex(tex: string, summary: string): string {
  return tex.replace(
    /(\\section\{SUMMARY\}[\s\S]*?\\begin\{onecolentry\}\s*)([\s\S]*?)(\s*\\end\{onecolentry\})/i,
    (_, pre, _old, post) => `${pre}${escapeLaTeX(summary)}${post}`,
  )
}

function injectExperienceIntoTex(tex: string, experience: ExperienceEntry[]): string {
  const expM = /(\\section\{EXPERIENCE\}[\s\S]*?)(?=\\section\{|\\end\{document\})/i.exec(tex)
  if (!expM || expM.index == null) return tex
  const expStart = expM.index
  const expEnd = expStart + expM[0].length
  let hlIdx = 0
  const newExp = expM[0].replace(
    /\\begin\{highlights\}([\s\S]*?)\\end\{highlights\}/g,
    (_match, inner) => {
      if (hlIdx >= experience.length) return _match
      const bullets = experience[hlIdx++].bullets
      const indentM = inner.match(/\n(\s+)\\item/)
      const indent = indentM ? indentM[1] : '                '
      const close = indent.length >= 4 ? indent.slice(0, -4) : '            '
      const newInner =
        '\n' + bullets.map(b => `${indent}\\item ${escapeLaTeX(b)}`).join('\n') + '\n' + close
      return `\\begin{highlights}${newInner}\\end{highlights}`
    },
  )
  if (hlIdx !== experience.length) return tex
  return tex.slice(0, expStart) + newExp + tex.slice(expEnd)
}

function parseSkillsFromTex(tex: string): Record<string, string> {
  const skills: Record<string, string> = {}
  const sM = tex.match(/\\section\{TECHNICAL SKILLS\}([\s\S]*?)(?=\\section\{|\\end\{document\})/i)
  if (!sM) return skills
  const re = /\\textbf\{([^:}]+):\}\s*([^\n\\]+)/g
  let m: RegExpExecArray | null
  while ((m = re.exec(sM[1])) !== null) skills[m[1].trim()] = m[2].trim()
  return skills
}

function injectSkillsIntoTex(tex: string, skills: Record<string, string>): string {
  let result = tex
  for (const [cat, val] of Object.entries(skills)) {
    const esc = cat.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    result = result.replace(
      new RegExp(`(\\\\textbf\\{${esc}:\\}\\s*)([^\\n\\\\]+)`),
      `$1${val}`,
    )
  }
  return result
}

// ── ATS Panel ─────────────────────────────────────────────────────────────────

function ATSPanel({ ats }: { ats: ReviewData['ats'] }) {
  const scoreClass = ats.overall >= 80 ? 'score-high' : ats.overall >= 65 ? 'score-medium' : 'score-low'
  return (
    <div className={styles.atsPanel}>
      <h4 style={{ marginBottom: '1rem' }}>ATS Score</h4>
      <div className={styles.scoreCenter}>
        <div className={`score-ring ${scoreClass}`} style={{ width: '80px', height: '80px', fontSize: '1.25rem' }}>
          {ats.overall}%
        </div>
        <p className="text-xs text-muted" style={{ marginTop: '6px' }}>
          {ats.overall >= 80 ? 'Strong match' : ats.overall >= 65 ? 'Good match' : 'Needs improvement'}
        </p>
      </div>
      <div className="divider" />
      <div className={styles.atsBreakdown}>
        <div className={styles.atsRow}>
          <span className="text-sm">Required skills</span>
          <span className="text-sm font-medium" style={{ color: 'var(--success-used)' }}>{ats.required_match}%</span>
        </div>
        <div className="progress-track" style={{ marginBottom: '12px' }}>
          <div className="progress-fill progress-success" style={{ width: `${ats.required_match}%` }} />
        </div>
        <div className={styles.atsRow}>
          <span className="text-sm">Nice-to-have</span>
          <span className="text-sm font-medium" style={{ color: 'var(--warning-used)' }}>{ats.nicetohave_match}%</span>
        </div>
        <div className="progress-track" style={{ marginBottom: '12px' }}>
          <div className="progress-fill progress-warning" style={{ width: `${ats.nicetohave_match}%` }} />
        </div>
        <div className={styles.atsRow}>
          <span className="text-sm">Title match</span>
          <span className={`badge ${ats.title_match ? 'badge-success' : 'badge-danger'}`}>
            {ats.title_match ? '✓ Yes' : '✗ No'}
          </span>
        </div>
        <div className={styles.atsRow} style={{ marginTop: '8px' }}>
          <span className="text-sm">Experience</span>
          <span className={`badge ${ats.experience_match ? 'badge-success' : 'badge-warning'}`}>
            {ats.experience_match ? '✓ Match' : '~ Close'}
          </span>
        </div>
      </div>
      <div className="divider" />
      {ats.required_missing.length > 0 && (
        <div style={{ marginBottom: '1rem' }}>
          <p className="text-xs font-medium" style={{ marginBottom: '8px', color: 'var(--danger-used)' }}>
            Missing required keywords
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
            {ats.required_missing.map(kw => (
              <span key={kw} className="badge badge-danger">{kw}</span>
            ))}
          </div>
        </div>
      )}
      {ats.required_found.length > 0 && (
        <div style={{ marginBottom: '1rem' }}>
          <p className="text-xs font-medium" style={{ marginBottom: '8px', color: 'var(--success-used)' }}>
            Matched keywords
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
            {ats.required_found.map(kw => (
              <span key={kw} className="badge badge-success">{kw}</span>
            ))}
          </div>
        </div>
      )}
      <div className="divider" />
      <p className="text-xs font-medium" style={{ marginBottom: '8px' }}>Quality checks</p>
      <div className={styles.checks}>
        {ats.checks.map((c, i) => (
          <div key={i} className={styles.checkRow}>
            <span style={{ color: c.pass ? 'var(--success-used)' : 'var(--danger-used)', fontSize: '12px' }}>
              {c.pass ? '✓' : '✗'}
            </span>
            <span className="text-xs text-muted">{c.label}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Job Fit Panel ─────────────────────────────────────────────────────────────

function JobFitPanel({ jobFit }: { jobFit: NonNullable<ReviewData['job_fit']> }) {
  const scoreClass = jobFit.overall >= 80 ? 'score-high' : jobFit.overall >= 65 ? 'score-medium' : 'score-low'
  return (
    <div className={styles.atsPanel} style={{ borderTop: '1px solid var(--border)', paddingTop: '1.25rem' }}>
      <h4 style={{ marginBottom: '1rem' }}>Job Fit Score</h4>
      <div className={styles.scoreCenter}>
        <div className={`score-ring ${scoreClass}`} style={{ width: '80px', height: '80px', fontSize: '1.25rem' }}>
          {jobFit.overall}%
        </div>
        <p className="text-xs text-muted" style={{ marginTop: '6px' }}>
          {jobFit.overall >= 80 ? 'Strong fit' : jobFit.overall >= 65 ? 'Good fit' : 'Partial fit'}
        </p>
      </div>
      <div className="divider" />
      <div className={styles.atsBreakdown}>
        {jobFit.dimensions.map((dim, i) => {
          const color = dim.score >= 75 ? 'var(--success-used)' : dim.score >= 60 ? 'var(--warning-used)' : 'var(--danger-used)'
          const fill = dim.score >= 75 ? 'progress-success' : dim.score >= 60 ? 'progress-warning' : 'progress-danger'
          return (
            <div key={i}>
              <div className={styles.atsRow}>
                <span className="text-sm">{dim.label}</span>
                <span className="text-sm font-medium" style={{ color }}>{dim.score}%</span>
              </div>
              <div className="progress-track" style={{ marginBottom: '4px' }}>
                <div className={`progress-fill ${fill}`} style={{ width: `${dim.score}%` }} />
              </div>
              <p className="text-xs text-muted" style={{ marginBottom: '10px' }}>{dim.detail}</p>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ── Evaluation Panel (career-ops) ─────────────────────────────────────────────

function EvaluationPanel({ evaluation }: { evaluation: NonNullable<ReviewData['evaluation']> }) {
  const gradeColor = (g: string) => {
    if (g === 'A') return 'var(--success-used)'
    if (g === 'B') return 'var(--highlight-used)'
    if (g === 'C') return 'var(--warning-used)'
    return 'var(--danger-used)'
  }
  const strengthBadge = (s: string) => {
    const cls = s === 'strong' ? 'badge-success' : s === 'moderate' ? 'badge-warning' : 'badge-danger'
    return <span className={`badge ${cls}`}>{s}</span>
  }
  const severityBadge = (s: string) => {
    const cls = s === 'high' ? 'badge-danger' : s === 'medium' ? 'badge-warning' : 'badge-success'
    return <span className={`badge ${cls}`}>{s}</span>
  }

  return (
    <div className={styles.atsPanel} style={{ borderTop: '1px solid var(--border)', paddingTop: '1.25rem' }}>
      <h4 style={{ marginBottom: '1rem' }}>Candidate Evaluation</h4>

      {/* Fit score ring + grade */}
      <div className={styles.scoreCenter}>
        <div
          style={{
            width: 80, height: 80, borderRadius: '50%',
            display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
            border: `3px solid ${gradeColor(evaluation.grade)}`,
            fontSize: '1.5rem', fontWeight: 700, color: gradeColor(evaluation.grade),
          }}
        >
          {evaluation.grade}
        </div>
        <p className="text-xs text-muted" style={{ marginTop: 6 }}>
          Fit score: {evaluation.fit_score.toFixed(1)} / 5.0
        </p>
      </div>

      {/* CV Match table */}
      {evaluation.cv_match?.length > 0 && (
        <>
          <div className="divider" />
          <p className="text-xs font-medium" style={{ marginBottom: 8 }}>Requirement → Proof Point</p>
          {evaluation.cv_match.slice(0, 6).map((m, i) => (
            <div key={i} style={{ marginBottom: 8 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 4 }}>
                <span className="text-xs" style={{ color: 'var(--text-secondary)', flex: 1 }}>{m.requirement}</span>
                {strengthBadge(m.strength)}
              </div>
              <p className="text-xs text-muted" style={{ marginTop: 2 }}>{m.proof_point}</p>
            </div>
          ))}
        </>
      )}

      {/* Gaps */}
      {evaluation.gaps?.length > 0 && (
        <>
          <div className="divider" />
          <p className="text-xs font-medium" style={{ marginBottom: 8 }}>Gaps</p>
          {evaluation.gaps.slice(0, 4).map((g, i) => (
            <div key={i} style={{ marginBottom: 8 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 4 }}>
                <span className="text-xs" style={{ color: 'var(--text-secondary)', flex: 1 }}>{g.gap}</span>
                {severityBadge(g.severity)}
              </div>
              {g.mitigation && (
                <p className="text-xs text-muted" style={{ marginTop: 2 }}>{g.mitigation}</p>
              )}
            </div>
          ))}
        </>
      )}

      {/* Personalization hooks */}
      {evaluation.personalization_hooks?.length > 0 && (
        <>
          <div className="divider" />
          <p className="text-xs font-medium" style={{ marginBottom: 8 }}>Cover Letter Hooks</p>
          {evaluation.personalization_hooks.slice(0, 3).map((h, i) => (
            <div key={i} style={{ display: 'flex', gap: 6, marginBottom: 6 }}>
              <span style={{ color: 'var(--highlight-used)', fontSize: 10 }}>→</span>
              <p className="text-xs text-muted">{h}</p>
            </div>
          ))}
        </>
      )}
    </div>
  )
}

// ── Keywords Panel ─────────────────────────────────────────────────────────────

interface KeywordsPanelProps {
  required: string[]
  niceToHave: string[]
  found: string[]
  recompiling: boolean
  onRecompile: (keywords: string[]) => void
}

function KeywordsPanel({ required, niceToHave, found, recompiling, onRecompile }: KeywordsPanelProps) {
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [custom, setCustom] = useState('')
  const foundSet = new Set(found.map(k => k.toLowerCase()))

  const toggle = (kw: string) =>
    setSelected(prev => {
      const arr = Array.from(prev)
      return prev.has(kw)
        ? new Set(arr.filter(k => k !== kw))
        : new Set(arr.concat([kw]))
    })

  const addCustom = () => {
    const kw = custom.trim()
    if (!kw) return
    setSelected(prev => new Set(Array.from(prev).concat([kw])))
    setCustom('')
  }

  const allKeywords = Array.from(new Set(required.concat(niceToHave)))

  return (
    <div className={styles.kwPanel}>
      <h4 style={{ marginBottom: '0.75rem' }}>Keywords</h4>
      <div className={styles.tagCloud}>
        {allKeywords.map(kw => {
          const isFound = foundSet.has(kw.toLowerCase())
          const isSel = selected.has(kw)
          return (
            <button
              key={kw}
              className={`${styles.kwTag} ${isFound ? styles.kwFound : isSel ? styles.kwSelected : styles.kwMissing}`}
              onClick={() => !isFound && toggle(kw)}
              title={isFound ? 'Already in resume' : 'Click to select'}
            >
              {isFound && '✓ '}{kw}
            </button>
          )
        })}
      </div>
      <div className={styles.kwCustomRow}>
        <input
          className={styles.kwInput}
          value={custom}
          onChange={e => setCustom(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && addCustom()}
          placeholder="Add custom keyword..."
        />
        <button className={styles.kwAddBtn} onClick={addCustom}>+</button>
      </div>
      {selected.size > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px', marginBottom: '8px' }}>
          {Array.from(selected).map(kw => (
            <button
              key={kw}
              className={`${styles.kwTag} ${styles.kwSelected}`}
              onClick={() => toggle(kw)}
            >
              {kw} ×
            </button>
          ))}
        </div>
      )}
      <button
        className="btn btn-primary btn-sm"
        style={{ width: '100%' }}
        onClick={() => onRecompile(Array.from(selected))}
        disabled={selected.size === 0 || recompiling}
      >
        {recompiling ? 'Incorporating...' : `Recompile with ${selected.size > 0 ? selected.size + ' ' : ''}Keyword${selected.size !== 1 ? 's' : ''}`}
      </button>
    </div>
  )
}

// ── Skills Panel ───────────────────────────────────────────────────────────────

interface SkillsPanelProps {
  skills: Record<string, string>
  loading: boolean
  onUpdate: (skills: Record<string, string>) => void
}

const cleanLabel = (s: string) => s.replace(/\\&/g, '&').replace(/\\%/g, '%')

function SkillsPanel({ skills, loading, onUpdate }: SkillsPanelProps) {
  const [local, setLocal] = useState<Record<string, string>>(skills)
  useEffect(() => { setLocal(skills) }, [skills])

  return (
    <div className={styles.skillsPanel}>
      <h4 style={{ marginBottom: '0.75rem' }}>Technical Skills</h4>
      {Object.entries(local).map(([cat, val]) => (
        <div key={cat} className={styles.skillRow}>
          <label className={styles.skillLabel}>{cleanLabel(cat)}</label>
          <input
            className={styles.skillInput}
            value={val}
            onChange={e => setLocal(prev => ({ ...prev, [cat]: e.target.value }))}
          />
        </div>
      ))}
      <button
        className="btn btn-secondary btn-sm"
        style={{ width: '100%', marginTop: '8px' }}
        onClick={() => onUpdate(local)}
        disabled={loading}
      >
        {loading ? 'Updating...' : 'Update Skills'}
      </button>
    </div>
  )
}

// ── Structured Editor ─────────────────────────────────────────────────────────

interface StructuredEditorProps {
  summary: string
  experience: ExperienceEntry[]
  onSummaryChange: (s: string) => void
  onBulletChange: (jobIdx: number, bulletIdx: number, value: string) => void
}

function StructuredEditor({ summary, experience, onSummaryChange, onBulletChange }: StructuredEditorProps) {
  return (
    <div className={styles.structuredEditor}>
      <div className={styles.structSection}>
        <p className={styles.structLabel}>Summary</p>
        <textarea
          className={styles.summaryArea}
          value={summary}
          onChange={e => onSummaryChange(e.target.value)}
          rows={3}
        />
      </div>
      {experience.map((job, jIdx) => (
        <div key={`${job.company}-${jIdx}`} className={styles.structSection}>
          <p className={styles.structJobHeader}>{job.company}</p>
          <p className={styles.structLabel}>{job.title}</p>
          {job.bullets.map((bullet, bIdx) => (
            <div key={bIdx} className={styles.bulletItem}>
              <div className={styles.bulletDot} />
              <textarea
                className={styles.bulletInput}
                value={bullet}
                onChange={e => onBulletChange(jIdx, bIdx, e.target.value)}
                rows={2}
              />
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

// ── Main Page ─────────────────────────────────────────────────────────────────

export default function ReviewPage() {
  const { id } = useParams()

  const [data, setData] = useState<ReviewData | null>(null)
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState<Tab>('resume')
  const [editorMode, setEditorMode] = useState<EditorMode>('structured')
  const [resumeTex, setResumeTex] = useState('')
  const [clTex, setClTex] = useState('')
  const [editedSummary, setEditedSummary] = useState('')
  const [editedExperience, setEditedExperience] = useState<ExperienceEntry[]>([])
  const [editedSkills, setEditedSkills] = useState<Record<string, string>>({})
  const [recompiling, setRecompiling] = useState(false)
  const [updatingKeywords, setUpdatingKeywords] = useState(false)
  const [updatingSkills, setUpdatingSkills] = useState(false)
  const [pdfKey, setPdfKey] = useState(0)
  const [autoRecompileEnabled, setAutoRecompileEnabled] = useState(false)

  // Debounce raw LaTeX changes — auto-recompile 2s after user stops typing
  const debouncedResumeTex = useDebounce(resumeTex, 2000)
  const debouncedClTex = useDebounce(clTex, 2000)

  useEffect(() => {
    apiGet(`/api/jobs/${id}`)
      .then(r => r.json())
      .then(d => {
        setData(d)
        setResumeTex(d.resume_tex)
        setClTex(d.coverletter_tex)
        if (d.tailored_json?.summary) setEditedSummary(d.tailored_json.summary)
        if (d.tailored_json?.experience) setEditedExperience(d.tailored_json.experience)
        setEditedSkills(parseSkillsFromTex(d.resume_tex))
        setLoading(false)
        setTimeout(() => setAutoRecompileEnabled(true), 100)
      })
  }, [id])

  // Auto-recompile when debounced raw LaTeX changes (only in raw mode)
  useEffect(() => {
    if (!autoRecompileEnabled || !data || editorMode !== 'raw') return
    if (!debouncedResumeTex && !debouncedClTex) return
    handleRawRecompileSilent()
  }, [debouncedResumeTex, debouncedClTex])

  const handleRawRecompileSilent = useCallback(async () => {
    if (recompiling) return
    try {
      await apiPost('/api/recompile', { job_id: id, resume_tex: resumeTex, coverletter_tex: clTex })
      setPdfKey(k => k + 1)
    } catch (_) { /* silent */ }
  }, [id, resumeTex, clTex, recompiling])

  // Recompile from raw LaTeX (user-triggered)
  const handleRecompile = async () => {
    setRecompiling(true)
    try {
      await apiPost('/api/recompile', { job_id: id, resume_tex: resumeTex, coverletter_tex: clTex })
      setPdfKey(k => k + 1)
    } catch (e) {
      console.error('Recompile failed:', e)
    } finally {
      setRecompiling(false)
    }
  }

  // Recompile from structured editor (inject → raw → compile)
  const handleStructuredRecompile = async () => {
    setRecompiling(true)
    try {
      let newTex = resumeTex
      newTex = injectSummaryIntoTex(newTex, editedSummary)
      newTex = injectExperienceIntoTex(newTex, editedExperience)
      setResumeTex(newTex)
      await apiPost('/api/recompile', { job_id: id, resume_tex: newTex, coverletter_tex: clTex })
      setPdfKey(k => k + 1)
    } catch (e) {
      console.error('Structured recompile failed:', e)
    } finally {
      setRecompiling(false)
    }
  }

  // Skills update
  const handleSkillsUpdate = async (skills: Record<string, string>) => {
    setUpdatingSkills(true)
    try {
      const newTex = injectSkillsIntoTex(resumeTex, skills)
      setResumeTex(newTex)
      await apiPost('/api/recompile', { job_id: id, resume_tex: newTex, coverletter_tex: clTex })
      setPdfKey(k => k + 1)
    } catch (e) {
      console.error('Skills update failed:', e)
    } finally {
      setUpdatingSkills(false)
    }
  }

  // Keywords AI recompile
  const handleKeywordsRecompile = async (keywords: string[]) => {
    setUpdatingKeywords(true)
    try {
      const res = await apiPost('/api/recompile/keywords', { job_id: id, keywords_to_add: keywords })
      const result = await res.json()
      if (result.resume_tex) {
        setResumeTex(result.resume_tex)
        setEditedSkills(parseSkillsFromTex(result.resume_tex))
      }
      if (result.structured) {
        if (result.structured.summary) setEditedSummary(result.structured.summary)
        if (result.structured.experience) setEditedExperience(result.structured.experience)
      }
      setPdfKey(k => k + 1)
    } catch (e) {
      console.error('Keywords recompile failed:', e)
    } finally {
      setUpdatingKeywords(false)
    }
  }

  const handleBulletChange = (jobIdx: number, bulletIdx: number, value: string) => {
    setEditedExperience(prev => {
      const next = prev.map((j, ji) =>
        ji !== jobIdx ? j : { ...j, bullets: j.bullets.map((b, bi) => (bi !== bulletIdx ? b : value)) },
      )
      return next
    })
  }

  const abbreviateTitle = (title: string) =>
    title
      .replace(/,/g, '')
      .replace(/\bSoftware\b/g, 'SW')
      .replace(/\bEngineer\b/g, 'Eng')
      .replace(/\bSenior\b/g, 'Sr')
      .replace(/\bManager\b/g, 'Mgr')
      .replace(/\bDeveloper\b/g, 'Dev')
      .replace(/\bMachine Learning\b/gi, 'ML')
      .replace(/\bIntelligence\b/g, 'Intel')
      .replace(/\bAssociate\b/g, 'Assoc')
      .replace(/\bSpecialist\b/g, 'Spec')
      .replace(/\s+/g, '_')

  const handleDownload = async (type: 'resume' | 'coverletter') => {
    if (!data) return
    const shortRole = abbreviateTitle(data.job_title)
    const company = data.company.replace(/\s+/g, '_')
    const filename =
      type === 'resume'
        ? `Sreyas_Gangji_Resume_${shortRole}_${company}.pdf`
        : `Sreyas_Gangji_CoverLetter_${shortRole}_${company}.pdf`
    const url = type === 'resume' ? data.resume_pdf_url : data.coverletter_pdf_url
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
  }

  if (loading)
    return (
      <div style={{ padding: '2rem', display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
        <div style={{ textAlign: 'center' }}>
          <div
            style={{
              width: '40px', height: '40px',
              border: '3px solid var(--border)', borderTopColor: 'var(--brand)',
              borderRadius: '50%', animation: 'spin 0.8s linear infinite',
              margin: '0 auto 1rem',
            }}
          />
          <p className="text-muted">Loading your documents...</p>
        </div>
      </div>
    )

  if (!data) return <div style={{ padding: '2rem' }}><p>Job not found.</p></div>

  const isStructuredAvailable = !!(data.tailored_json?.experience?.length)
  const activeMode: EditorMode = tab === 'coverletter' ? 'raw' : editorMode

  const currentTex = tab === 'resume' ? resumeTex : clTex
  const setCurrentTex = tab === 'resume' ? setResumeTex : setClTex
  const pdfUrl = `${tab === 'resume' ? data.resume_pdf_url : data.coverletter_pdf_url}?k=${pdfKey}`

  const recompileAction = activeMode === 'structured' ? handleStructuredRecompile : handleRecompile

  return (
    <div className={styles.root}>

      {/* Top bar */}
      <div className={styles.topBar}>
        <div>
          <h3 style={{ marginBottom: '2px' }}>{data.job_title}</h3>
          <p className="text-sm text-muted">{data.company}</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            className="btn btn-secondary btn-sm"
            onClick={recompileAction}
            disabled={recompiling}
          >
            {recompiling ? (
              <span
                className="animate-spin"
                style={{ display: 'inline-block', width: '14px', height: '14px', border: '2px solid var(--border)', borderTopColor: 'var(--brand)', borderRadius: '50%' }}
              />
            ) : (
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="1 4 1 10 7 10" /><path d="M3.51 15a9 9 0 1 0 .49-3.37" />
              </svg>
            )}
            {recompiling ? 'Compiling...' : 'Recompile'}
          </button>
          <button className="btn btn-secondary btn-sm" onClick={() => handleDownload('resume')}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" />
            </svg>
            Resume PDF
          </button>
          <button className="btn btn-primary btn-sm" onClick={() => handleDownload('coverletter')}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
              <polyline points="7 10 12 15 17 10" /><line x1="12" y1="15" x2="12" y2="3" />
            </svg>
            Cover Letter PDF
          </button>
        </div>
      </div>

      {/* 3-panel layout */}
      <div className={styles.panels}>

        {/* Left: Editor */}
        <div className={styles.editorPanel}>
          <div className={styles.tabBar}>
            <button
              className={`${styles.tab} ${tab === 'resume' ? styles.tabActive : ''}`}
              onClick={() => setTab('resume')}
            >
              Resume
            </button>
            <button
              className={`${styles.tab} ${tab === 'coverletter' ? styles.tabActive : ''}`}
              onClick={() => setTab('coverletter')}
            >
              Cover Letter
            </button>
            {tab === 'resume' && (
              <div className={styles.modeToggle}>
                <button
                  className={`${styles.modeBtn} ${editorMode === 'structured' ? styles.modeBtnActive : ''}`}
                  onClick={() => setEditorMode('structured')}
                >
                  Structured
                </button>
                <button
                  className={`${styles.modeBtn} ${editorMode === 'raw' ? styles.modeBtnActive : ''}`}
                  onClick={() => setEditorMode('raw')}
                >
                  Raw LaTeX
                </button>
              </div>
            )}
          </div>

          {activeMode === 'structured' ? (
            <StructuredEditor
              summary={editedSummary}
              experience={editedExperience}
              onSummaryChange={setEditedSummary}
              onBulletChange={handleBulletChange}
            />
          ) : (
            <textarea
              className="tex-editor"
              style={{ flex: 1, borderRadius: '0 0 8px 8px', borderTop: 'none' }}
              value={currentTex}
              onChange={e => setCurrentTex(e.target.value)}
              spellCheck={false}
            />
          )}
        </div>

        {/* Center: PDF Preview */}
        <div className={styles.previewPanel}>
          <div className={styles.previewLabel}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
              <polyline points="14 2 14 8 20 8" />
            </svg>
            PDF Preview — {tab === 'resume' ? 'Resume' : 'Cover Letter'}
          </div>
          <iframe
            key={`${tab}-${pdfKey}`}
            src={pdfUrl}
            className="pdf-preview"
            title="PDF Preview"
            style={{ flex: 1, background: '#fff', borderRadius: '8px' }}
          />
        </div>

        {/* Right: ATS + Job Fit + Evaluation + Keywords + Skills */}
        <div className={styles.atsColumn}>
          <ATSPanel ats={data.ats} />
          {data.job_fit && <JobFitPanel jobFit={data.job_fit} />}
          {data.evaluation && data.evaluation.cv_match && (
            <EvaluationPanel evaluation={data.evaluation} />
          )}
          <KeywordsPanel
            required={data.keywords_required}
            niceToHave={data.keywords_nice_to_have}
            found={data.ats.required_found}
            recompiling={updatingKeywords}
            onRecompile={handleKeywordsRecompile}
          />
          {Object.keys(editedSkills).length > 0 && (
            <SkillsPanel
              skills={editedSkills}
              loading={updatingSkills}
              onUpdate={handleSkillsUpdate}
            />
          )}
        </div>

      </div>
    </div>
  )
}
