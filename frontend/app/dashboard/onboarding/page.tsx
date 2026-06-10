'use client'

import { useState, useRef, Fragment } from 'react'
import { useRouter } from 'next/navigation'
import { createClient } from '@/lib/supabase'
import { apiPost } from '@/lib/api'
import styles from './onboarding.module.css'

type Step = 1 | 2 | 3 | 4

const TARGET_ROLES = [
  'ML Engineer', 'Software Engineer (AI/ML)', 'Backend Engineer',
  'Data Engineer', 'MLOps Engineer', 'Platform Engineer',
  'Full Stack Engineer', 'Site Reliability Engineer',
]

const DEFAULT_METRICS = [
  '500K+ records daily with sub-120ms latency',
  '~30% ML inference performance improvement',
  '35% reduction in data processing latency',
  '25-30% improvement in data availability',
  '12% improvement in end-to-end inference accuracy',
  '20 developer hours saved per week',
  '~60% reduction in manual debugging effort',
  '100+ internal data scientists served',
  '1.5M+ members analyzed across datasets',
]

export default function OnboardingPage() {
  const router = useRouter()
  const fileRef = useRef<HTMLInputElement>(null)

  const [step, setStep] = useState<Step>(1)
  const [cvText, setCvText] = useState('')
  const [cvPreview, setCvPreview] = useState('')
  const [uploading, setUploading] = useState(false)
  const [uploadName, setUploadName] = useState('')

  const [targetRoles, setTargetRoles] = useState<string[]>(['ML Engineer', 'Software Engineer (AI/ML)'])
  const [location, setLocation] = useState('')
  const [openToRelocate, setOpenToRelocate] = useState(true)
  const [narrative, setNarrative] = useState('')
  const [yearsExp, setYearsExp] = useState('')

  const [selectedMetrics, setSelectedMetrics] = useState<Set<string>>(
    new Set(DEFAULT_METRICS.slice(0, 5))
  )

  const [saving, setSaving] = useState(false)
  const [done, setDone] = useState(false)

  const toggleRole = (role: string) => {
    setTargetRoles(prev =>
      prev.includes(role) ? prev.filter(r => r !== role) : [...prev, role]
    )
  }

  const toggleMetric = (m: string) => {
    setSelectedMetrics(prev => {
      const next = new Set(prev)
      next.has(m) ? next.delete(m) : next.add(m)
      return next
    })
  }

  const handleFileUpload = async (file: File) => {
    setUploading(true)
    setUploadName(file.name)
    try {
      const formData = new FormData()
      formData.append('file', file)
      const res = await fetch('/api/resumes/upload', { method: 'POST', body: formData })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Upload failed')
      // After upload, fetch the base resume as plain text for preview
      const cvRes = await apiPost('/api/onboarding/extract-cv', { file_id: data.file?.id })
      if (cvRes.ok) {
        const cvData = await cvRes.json()
        setCvText(cvData.cv_md || '')
        setCvPreview((cvData.cv_md || '').slice(0, 800))
      }
      setStep(2)
    } catch (err) {
      alert('Upload failed: ' + (err as Error).message)
    } finally {
      setUploading(false)
    }
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    const file = e.dataTransfer.files[0]
    if (file) handleFileUpload(file)
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      const supabase = createClient()
      const { data: { session } } = await supabase.auth.getSession()

      const profile = {
        name: session?.user?.user_metadata?.full_name || session?.user?.email?.split('@')[0] || 'User',
        email: session?.user?.email || '',
        location,
        open_to_relocate: openToRelocate,
        target_roles: targetRoles,
        seniority: yearsExp ? `${yearsExp}+ years` : 'Mid-level',
        narrative: narrative || 'Software engineer specializing in backend systems and data engineering.',
        strengths: Array.from(selectedMetrics).slice(0, 5).map(m => m.split(' ').slice(0, 4).join(' ')),
        not_a_fit: [],
      }

      const proofPoints = {
        metrics: Array.from(selectedMetrics),
        technologies_used: [],
        companies: [],
        roles: targetRoles,
      }

      const res = await apiPost('/api/onboarding/save-profile', {
        cv_md: cvText,
        profile_json: profile,
        proof_points: proofPoints,
      })

      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Save failed')
      }

      setDone(true)
      setTimeout(() => router.push('/dashboard'), 1500)
    } catch (err) {
      alert('Save failed: ' + (err as Error).message)
    } finally {
      setSaving(false)
    }
  }

  const stepDotClass = (s: number) =>
    s < step ? styles.stepDotDone : s === step ? styles.stepDotActive : styles.stepDot

  const lineClass = (s: number) => s < step ? styles.stepLineDone : styles.stepLine

  return (
    <div className={styles.root}>
      <div className={styles.card}>

        {/* Logo */}
        <div className={styles.logo}>
          <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
            <rect width="28" height="28" rx="8" fill="#30579C"/>
            <path d="M7 9h9M7 14h14M7 19h11" stroke="#fff" strokeWidth="2" strokeLinecap="round"/>
            <circle cx="21" cy="9" r="2.5" fill="#5BB8E8"/>
          </svg>
          <span className={styles.logoText}>Velura</span>
        </div>

        {/* Step indicator */}
        <div className={styles.steps}>
          {[1, 2, 3, 4].map((s, i) => (
            <Fragment key={s}>
              <div className={`${styles.stepDot} ${stepDotClass(s)}`}>
                {s < step ? '✓' : s}
              </div>
              {i < 3 && <div className={`${styles.stepLine} ${lineClass(s)}`} />}
            </Fragment>
          ))}
        </div>

        {done && (
          <div style={{ textAlign: 'center', padding: '2rem 0' }}>
            <div className={styles.successIcon}>
              <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <path d="M20 6L9 17l-5-5"/>
              </svg>
            </div>
            <h2 className={styles.stepTitle}>You're all set!</h2>
            <p className={styles.stepSubtitle}>Redirecting to your dashboard...</p>
          </div>
        )}

        {!done && step === 1 && (
          <>
            <h2 className={styles.stepTitle}>Upload your resume</h2>
            <p className={styles.stepSubtitle}>We'll read it once to build your career profile. Accepts PDF, DOCX, or LaTeX.</p>

            <div
              className={styles.uploadZone}
              onDrop={handleDrop}
              onDragOver={e => e.preventDefault()}
              onClick={() => fileRef.current?.click()}
            >
              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.docx,.tex"
                style={{ display: 'none' }}
                onChange={e => e.target.files?.[0] && handleFileUpload(e.target.files[0])}
              />
              {uploading ? (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px' }}>
                  <div className={styles.spinner} style={{ width: 32, height: 32 }} />
                  <p className={styles.uploadLabel}>Processing {uploadName}...</p>
                </div>
              ) : (
                <>
                  <div className={styles.uploadIcon}>
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                      <polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>
                    </svg>
                  </div>
                  <p className={styles.uploadLabel}>Drop your resume here or click to browse</p>
                  <p className={styles.uploadSub}>PDF, DOCX, or .tex — max 5MB</p>
                </>
              )}
            </div>

            <div className={styles.actions}>
              <button className="btn btn-secondary btn-sm" onClick={() => setStep(2)}>
                Skip — I'll paste it manually
              </button>
            </div>
          </>
        )}

        {!done && step === 2 && (
          <>
            <h2 className={styles.stepTitle}>Quick profile setup</h2>
            <p className={styles.stepSubtitle}>4 questions. Takes 60 seconds.</p>

            <div className={styles.fieldGroup}>
              <div>
                <p className={styles.fieldLabel}>What roles are you targeting?</p>
                <div className={styles.tagCloud}>
                  {TARGET_ROLES.map(role => (
                    <button
                      key={role}
                      className={`${styles.tag} ${targetRoles.includes(role) ? styles.tagActive : ''}`}
                      onClick={() => toggleRole(role)}
                    >
                      {role}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <p className={styles.fieldLabel}>Where are you located?</p>
                <input
                  className="input"
                  value={location}
                  onChange={e => setLocation(e.target.value)}
                  placeholder="e.g. Chicago, IL"
                />
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 8, cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={openToRelocate}
                    onChange={e => setOpenToRelocate(e.target.checked)}
                  />
                  <span className={styles.fieldHint}>Open to relocate</span>
                </label>
              </div>

              <div>
                <p className={styles.fieldLabel}>What makes you unique as an engineer? (one sentence)</p>
                <textarea
                  className="input"
                  style={{ resize: 'vertical', minHeight: 72 }}
                  value={narrative}
                  onChange={e => setNarrative(e.target.value)}
                  placeholder="e.g. Python-first backend/ML engineer specializing in high-throughput data pipelines and RAG systems..."
                />
              </div>

              <div>
                <p className={styles.fieldLabel}>Years of experience</p>
                <input
                  className="input"
                  style={{ width: 120 }}
                  value={yearsExp}
                  onChange={e => setYearsExp(e.target.value)}
                  placeholder="e.g. 4"
                  type="number"
                  min={0}
                  max={50}
                />
              </div>
            </div>

            <div className={styles.actions}>
              <button className="btn btn-secondary btn-sm" onClick={() => setStep(1)}>Back</button>
              <button className="btn btn-primary btn-sm" onClick={() => setStep(3)}>Continue</button>
            </div>
          </>
        )}

        {!done && step === 3 && (
          <>
            <h2 className={styles.stepTitle}>Confirm your proof points</h2>
            <p className={styles.stepSubtitle}>These are the verified metrics Velura will use in your resume and cover letters. Select the ones that apply to you.</p>

            <div className={styles.metricsGrid}>
              {DEFAULT_METRICS.map(m => (
                <div
                  key={m}
                  className={`${styles.metricCard} ${selectedMetrics.has(m) ? styles.metricCardSelected : ''}`}
                  onClick={() => toggleMetric(m)}
                >
                  <div className={`${styles.metricCheck} ${selectedMetrics.has(m) ? styles.metricCheckSelected : ''}`}>
                    {selectedMetrics.has(m) && (
                      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                        <path d="M20 6L9 17l-5-5"/>
                      </svg>
                    )}
                  </div>
                  <span className={styles.metricText}>{m}</span>
                </div>
              ))}
            </div>

            <div className={styles.actions}>
              <button className="btn btn-secondary btn-sm" onClick={() => setStep(2)}>Back</button>
              <button className="btn btn-primary btn-sm" onClick={() => setStep(4)}>Continue</button>
            </div>
          </>
        )}

        {!done && step === 4 && (
          <>
            <h2 className={styles.stepTitle}>Ready to go</h2>
            <p className={styles.stepSubtitle}>Here's your career-ops profile. Velura will use this to tailor every resume with your real experience.</p>

            <div className={styles.preview}>
              <p className={styles.previewLabel}>Target Roles</p>
              <div className={styles.previewRoles}>
                {targetRoles.length > 0
                  ? targetRoles.map(r => (
                      <span key={r} className="keyword-tag">{r}</span>
                    ))
                  : <span className="text-muted text-sm">None selected</span>
                }
              </div>
            </div>

            <div className={styles.preview}>
              <p className={styles.previewLabel}>Proof Points ({selectedMetrics.size})</p>
              <div className={styles.proofList}>
                {Array.from(selectedMetrics).map(m => (
                  <div key={m} className={styles.proofItem}>
                    <svg className={styles.proofIcon} width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                      <path d="M20 6L9 17l-5-5"/>
                    </svg>
                    <span>{m}</span>
                  </div>
                ))}
                {selectedMetrics.size === 0 && (
                  <span className="text-muted text-sm">No proof points selected</span>
                )}
              </div>
            </div>

            {cvPreview && (
              <div className={styles.preview}>
                <p className={styles.previewLabel}>CV Preview</p>
                <p className={styles.previewText}>{cvPreview}{cvText.length > 800 ? '...' : ''}</p>
              </div>
            )}

            <div className={styles.actions}>
              <button className="btn btn-secondary btn-sm" onClick={() => setStep(3)}>Back</button>
              <button className="btn btn-primary" onClick={handleSave} disabled={saving}>
                {saving ? <><span className={styles.spinner} />&nbsp;Saving...</> : 'Save & Start Tailoring'}
              </button>
            </div>
          </>
        )}

      </div>
    </div>
  )
}
