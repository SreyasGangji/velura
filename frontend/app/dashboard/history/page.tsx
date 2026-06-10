'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { apiGet } from '@/lib/api'
import styles from './history.module.css'

interface Job {
  id: string
  company: string
  title: string
  date: string
  ats_score: number
  status: 'tailored' | 'pending' | 'error'
  keywords_required: string[]
  keywords_nice_to_have: string[]
}

function ScoreBadge({ score }: { score: number }) {
  const cls = score >= 80 ? 'badge-success' : score >= 65 ? 'badge-warning' : 'badge-danger'
  return <span className={`badge ${cls}`}>{score}% ATS</span>
}

function abbreviateTitle(title: string) {
  return title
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
}

function JobCard({ job }: { job: Job }) {
  const handleDownload = () => {
    const shortRole = abbreviateTitle(job.title)
    const company = job.company.replace(/\s+/g, '_')
    const a = document.createElement('a')
    a.href = `/api/jobs/${job.id}/pdf/resume`
    a.download = `Sreyas_Gangji_Resume_${shortRole}_${company}.pdf`
    a.click()
  }

  return (
    <div className={`${styles.jobCard} card card-interactive`}>
      <div className="flex items-center justify-between" style={{ marginBottom: '0.5rem' }}>
        <div>
          <h4 style={{ color: 'var(--text-primary)', marginBottom: '2px' }}>{job.title}</h4>
          <p className="text-sm text-muted">{job.company}</p>
        </div>
        <ScoreBadge score={job.ats_score} />
      </div>

      <div className={styles.jobDetails} style={{ marginBottom: '0.75rem' }}>
        <div className="flex flex-wrap gap-3">
          <div>
            <span className="text-xs text-muted font-medium">Required Skills:</span>
            <div className="flex flex-wrap gap-1 mt-1">
              {job.keywords_required.map(kw => (
                <span key={kw} className="keyword-tag keyword-tag-sm">
                  {kw}
                </span>
              ))}
              {job.keywords_required.length === 0 && <span className="text-xs text-muted">None</span>}
            </div>
          </div>
          <div>
            <span className="text-xs text-muted font-medium">Nice-to-Have:</span>
            <div className="flex flex-wrap gap-1 mt-1">
              {job.keywords_nice_to_have.map(kw => (
                <span key={kw} className="keyword-tag keyword-tag-sm">
                  {kw}
                </span>
              ))}
              {job.keywords_nice_to_have.length === 0 && <span className="text-xs text-muted">None</span>}
            </div>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between">
        <span className="text-xs text-muted">
          {new Date(job.date).toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric'
          })}
        </span>
        <div className="flex gap-2">
          <Link href={`/dashboard/review/${job.id}`}>
            <button className="btn btn-ghost btn-sm">View Details</button>
          </Link>
          <button className="btn btn-secondary btn-sm" onClick={handleDownload}>
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            Download PDF
          </button>
        </div>
      </div>
    </div>
  )
}

export default function HistoryPage() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    // Fetch job history from API
    apiGet('/api/jobs?limit=10')
      .then(async (r) => {
        if (!r.ok) {
          throw new Error(`HTTP error! status: ${r.status}`)
        }
        const data = await r.json()
        setJobs(data.jobs || [])
        setLoading(false)
      })
      .catch((err) => {
        console.error('Failed to fetch jobs:', err)
        setError('Failed to load job history. Please try again later.')
        setLoading(false)
      })
  }, [])

  return (
    <div className={styles.root}>
      {/* Header */}
      <div className={styles.header}>
        <Link href="/dashboard">
          <button className="btn btn-ghost">← Back to Dashboard</button>
        </Link>
        <h1>Application History</h1>
        <p className="text-muted">
          View your past job applications and tailored resumes.
        </p>
      </div>

      {error && (
        <div className={styles.errorAlert}>
          <p>{error}</p>
        </div>
      )}

      {/* Stats */}
      <div className={styles.statsRow}>
        <div className={`card ${styles.statCard}`}>
          <p className="text-xs text-muted" style={{ marginBottom: '6px' }}>Total Applications</p>
          <span className={styles.statNum}>{jobs.length}</span>
        </div>
        <div className={`card ${styles.statCard}`}>
          <p className="text-xs text-muted" style={{ marginBottom: '6px' }}>Average ATS Score</p>
          <span className={styles.statNum} style={{ color: jobs.length ?
            (jobs.reduce((s, j) => s + j.ats_score, 0) / jobs.length >= 80 ? 'var(--success-used)' :
             jobs.reduce((s, j) => s + j.ats_score, 0) / jobs.length >= 60 ? 'var(--warning-used)' : 'var(--danger-used)') : 'var(--text-secondary)' }}>
            {jobs.length ? Math.round(jobs.reduce((s, j) => s + j.ats_score, 0) / jobs.length) : 0}%
          </span>
        </div>
      </div>

      {/* Jobs list */}
      <div className={styles.section}>
        <h2 style={{ marginBottom: '1.5rem' }}>Recent Applications</h2>

        {loading ? (
          <div className={styles.jobsList}>
            {[1,2,3,4,5].map(i => (
              <div key={i} className="card" style={{ height: '120px' }}>
                <div className="skeleton" style={{ height: '16px', width: '50%', marginBottom: '8px' }}/>
                <div className="skeleton" style={{ height: '12px', width: '30%' }}/>
                <div className="skeleton" style={{ height: '12px', width: '40%', marginTop: '8px' }}/>
                <div className="skeleton" style={{ height: '8px', width: '20%' }}/>
              </div>
            ))}
          </div>
        ) : jobs.length === 0 ? (
          <div className={styles.emptyState}>
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" style={{ color: 'var(--text-muted)', marginBottom: '16px' }}>
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
            </svg>
            <p style={{ marginBottom: '1rem', color: 'var(--text-secondary)' }}>
              No applications yet. Start by creating a new application.
            </p>
            <Link href="/dashboard/new">
              <button className="btn btn-primary">Create First Application</button>
            </Link>
          </div>
        ) : (
          <div className={styles.jobsList}>
            {jobs.map(job => <JobCard key={job.id} job={job} />)}
          </div>
        )}
      </div>
    </div>
  )
}