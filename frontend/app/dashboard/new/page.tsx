'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { apiPost } from '@/lib/api'
import styles from './new.module.css'

type Stage = 'input' | 'parsing' | 'keywords' | 'generating'

interface Keywords {
  required: string[]
  niceToHave: string[]
  ignored: string[]
}

export default function NewApplication() {
  const router = useRouter()
  const [stage, setStage] = useState<Stage>('input')
  const [jd, setJd] = useState('')
  const [company, setCompany] = useState('')
  const [jobTitle, setJobTitle] = useState('')
  const [keywords, setKeywords] = useState<Keywords>({ required: [], niceToHave: [], ignored: [] })
  const [progress, setProgress] = useState(0)
  const [progressMsg, setProgressMsg] = useState('')

  const handleParse = async () => {
    if (!jd.trim() || !company.trim() || !jobTitle.trim()) return
    setStage('parsing')

    try {
      const res = await apiPost('/api/parse-jd', { jd, company, jobTitle })
      const data = await res.json()
      setKeywords({
        required: data.required || [],
        niceToHave: data.nice_to_have || [],
        ignored: data.ignored || [],
      })
      setStage('keywords')
    } catch {
      setStage('input')
      alert('Failed to parse job description. Please try again.')
    }
  }

  const removeKeyword = (type: keyof Keywords, kw: string) => {
    setKeywords(prev => ({
      ...prev,
      [type]: prev[type].filter(k => k !== kw),
      ignored: type !== 'ignored' ? [...prev.ignored, kw] : prev.ignored,
    }))
  }

  const restoreKeyword = (kw: string) => {
    setKeywords(prev => ({
      ...prev,
      ignored: prev.ignored.filter(k => k !== kw),
      niceToHave: [...prev.niceToHave, kw],
    }))
  }

  const handleGenerate = async () => {
    setStage('generating')
    const messages = [
      'Analyzing job description...',
      'Tailoring resume bullets...',
      'Optimizing for ATS...',
      'Writing cover letter...',
      'Compiling to PDF...',
      'Running quality checks...',
    ]
    let i = 0
    const interval = setInterval(() => {
      setProgress(Math.min((i + 1) * 16, 95))
      setProgressMsg(messages[i] || messages[messages.length - 1])
      i++
      if (i >= messages.length) clearInterval(interval)
    }, 1800)

    try {
      const res = await apiPost('/api/generate', {
        jd,
        company,
        job_title: jobTitle,
        keywords: {
          required: keywords.required,
          nice_to_have: keywords.niceToHave,
          ignored: keywords.ignored,
        },
      })
      const data = await res.json()
      if (!res.ok) {
        throw new Error(data.detail || `Server error ${res.status}`)
      }
      clearInterval(interval)
      setProgress(100)
      setTimeout(() => router.push(`/dashboard/review/${data.job_id}`), 500)
    } catch (err) {
      clearInterval(interval)
      setStage('keywords')
      alert('Generation failed: ' + (err as Error).message)
    }
  }

  /* ── Stage: Input ───────────────────────── */
  if (stage === 'input') return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2>New Application</h2>
        <p className="text-muted">Paste the job description and let Velura tailor your resume.</p>
      </div>

      <div className={styles.stepBar}>
        <div className="step-item active"><div className="step-dot">1</div><span>Job Description</span></div>
        <div className="step-line"/>
        <div className="step-item"><div className="step-dot">2</div><span>Review Keywords</span></div>
        <div className="step-line"/>
        <div className="step-item"><div className="step-dot">3</div><span>Generate</span></div>
        <div className="step-line"/>
        <div className="step-item"><div className="step-dot">4</div><span>Review & Download</span></div>
      </div>

      <div className={styles.form}>
        <div className={styles.row2}>
          <div>
            <label className={styles.label}>Company Name *</label>
            <input className="input" placeholder="e.g. Google" value={company} onChange={e => setCompany(e.target.value)} />
          </div>
          <div>
            <label className={styles.label}>Job Title *</label>
            <input className="input" placeholder="e.g. Senior Software Engineer" value={jobTitle} onChange={e => setJobTitle(e.target.value)} />
          </div>
        </div>

        <div>
          <label className={styles.label}>Job Description *</label>
          <textarea
            className="input"
            style={{ minHeight: '320px', fontFamily: 'inherit' }}
            placeholder="Paste the full job description here. The more complete it is, the better the tailoring.&#10;&#10;Velura will automatically filter out boilerplate (EEO statements, salary info, commute requirements) and extract only the skills and requirements that actually matter."
            value={jd}
            onChange={e => setJd(e.target.value)}
          />
          <p className="text-xs text-muted" style={{ marginTop: '6px' }}>
            {jd.length > 0 ? `${jd.split(/\s+/).filter(Boolean).length} words` : 'Tip: include the full posting for best results'}
          </p>
        </div>

        <button
          className="btn btn-primary"
          style={{ width: '100%', padding: '0.875rem', justifyContent: 'center', fontSize: '1rem' }}
          onClick={handleParse}
          disabled={!jd.trim() || !company.trim() || !jobTitle.trim()}
        >
          Extract Keywords
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>
        </button>
      </div>
    </div>
  )

  /* ── Stage: Parsing ─────────────────────── */
  if (stage === 'parsing') return (
    <div className={styles.root}>
      <div className={styles.centered}>
        <div className={styles.parseAnimation}>
          <div className={styles.parseRing}/>
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="#30579C" strokeWidth="1.5">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
            <polyline points="14 2 14 8 20 8"/>
          </svg>
        </div>
        <h3 style={{ marginBottom: '8px' }}>Parsing job description...</h3>
        <p className="text-muted">Filtering boilerplate and extracting real requirements</p>
      </div>
    </div>
  )

  /* ── Stage: Keywords ────────────────────── */
  if (stage === 'keywords') return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2>Review Keywords</h2>
        <p className="text-muted">Remove any keywords that don't belong. Ignored ones won't affect your ATS score.</p>
      </div>

      <div className={styles.stepBar}>
        <div className="step-item done"><div className="step-dot">✓</div><span>Job Description</span></div>
        <div className="step-line"/>
        <div className="step-item active"><div className="step-dot">2</div><span>Review Keywords</span></div>
        <div className="step-line"/>
        <div className="step-item"><div className="step-dot">3</div><span>Generate</span></div>
        <div className="step-line"/>
        <div className="step-item"><div className="step-dot">4</div><span>Review & Download</span></div>
      </div>

      <div className={styles.keywordSections}>

        <div className="card">
          <div className="flex items-center gap-2" style={{ marginBottom: '0.75rem' }}>
            <span className="badge badge-success">Required</span>
            <span className="text-xs text-muted">High weight in ATS score · {keywords.required.length} keywords</span>
          </div>
          <div className={styles.tagWrap}>
            {keywords.required.map(kw => (
              <span key={kw} className="keyword-tag">
                {kw}
                <span className="remove" onClick={() => removeKeyword('required', kw)}>✕</span>
              </span>
            ))}
            {keywords.required.length === 0 && <span className="text-xs text-muted">None found</span>}
          </div>
        </div>

        <div className="card">
          <div className="flex items-center gap-2" style={{ marginBottom: '0.75rem' }}>
            <span className="badge badge-warning">Nice-to-have</span>
            <span className="text-xs text-muted">Lower weight · {keywords.niceToHave.length} keywords</span>
          </div>
          <div className={styles.tagWrap}>
            {keywords.niceToHave.map(kw => (
              <span key={kw} className="keyword-tag">
                {kw}
                <span className="remove" onClick={() => removeKeyword('niceToHave', kw)}>✕</span>
              </span>
            ))}
            {keywords.niceToHave.length === 0 && <span className="text-xs text-muted">None found</span>}
          </div>
        </div>

        {keywords.ignored.length > 0 && (
          <div className="card">
            <div className="flex items-center gap-2" style={{ marginBottom: '0.75rem' }}>
              <span className="badge badge-muted">Filtered out</span>
              <span className="text-xs text-muted">Boilerplate or noise — not used in scoring</span>
            </div>
            <div className={styles.tagWrap}>
              {keywords.ignored.map(kw => (
                <span key={kw} className="keyword-tag noise" onClick={() => restoreKeyword(kw)} title="Click to restore">
                  {kw}
                </span>
              ))}
            </div>
          </div>
        )}

      </div>

      <div className={styles.actions}>
        <button className="btn btn-secondary" onClick={() => setStage('input')}>← Back</button>
        <button
          className="btn btn-primary"
          style={{ minWidth: '180px', justifyContent: 'center' }}
          onClick={handleGenerate}
          disabled={keywords.required.length + keywords.niceToHave.length === 0}
        >
          Generate Resume + Cover Letter
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>
        </button>
      </div>
    </div>
  )

  /* ── Stage: Generating ──────────────────── */
  return (
    <div className={styles.root}>
      <div className={styles.centered}>
        <div className={styles.genProgress}>
          <div className="progress-track" style={{ width: '320px', height: '8px' }}>
            <div className="progress-fill progress-brand" style={{ width: `${progress}%` }}/>
          </div>
          <p className="text-sm text-muted" style={{ marginTop: '12px', textAlign: 'center' }}>{progressMsg}</p>
          <p className="text-xs text-muted" style={{ marginTop: '4px', textAlign: 'center' }}>{progress}%</p>
        </div>
        <h3 style={{ marginTop: '2rem', marginBottom: '8px' }}>Tailoring your documents...</h3>
        <p className="text-muted" style={{ textAlign: 'center', maxWidth: '360px' }}>
          AI is rewriting your bullets, compiling to PDF, and verifying single-page fit.
        </p>
      </div>
    </div>
  )
}
