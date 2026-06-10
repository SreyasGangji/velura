'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { apiGet } from '@/lib/api'
import styles from './home.module.css'

interface Job {
  id: string
  company: string
  title: string
  date: string
  ats_score: number
  status: 'tailored' | 'pending' | 'error'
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
    <div className={`card card-interactive ${styles.jobCard}`}>
      <div className="flex items-center justify-between" style={{ marginBottom: '0.5rem' }}>
        <div>
          <h4 style={{ color: 'var(--text-primary)', marginBottom: '2px' }}>{job.title}</h4>
          <p className="text-sm text-muted">{job.company}</p>
        </div>
        <ScoreBadge score={job.ats_score} />
      </div>
      <div className="flex items-center justify-between" style={{ marginTop: '0.75rem' }}>
        <span className="text-xs text-muted">{new Date(job.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })}</span>
        <div className="flex gap-2">
          <Link href={`/dashboard/review/${job.id}`}>
            <button className="btn btn-ghost btn-sm">View</button>
          </Link>
          <button className="btn btn-secondary btn-sm" onClick={handleDownload}>
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
            Download
          </button>
        </div>
      </div>
    </div>
  )
}

export default function DashboardHome() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    apiGet('/api/jobs')
      .then(r => r.json())
      .then(data => { setJobs(data.jobs || []); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  const avgAts = jobs.length ? Math.round(jobs.reduce((s, j) => s + j.ats_score, 0) / jobs.length) : 0

  return (
    <div className={styles.root}>

      {/* Header */}
      <div className={styles.header}>
        <div>
          <h2 style={{ marginBottom: '4px' }}>Dashboard</h2>
          <p className="text-muted">Your recent applications and tailored resumes.</p>
        </div>
        <Link href="/dashboard/new">
          <button className="btn btn-primary">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
            New Application
          </button>
        </Link>
      </div>

      {/* Stats row */}
      <div className={styles.statsRow}>
        <div className={`card ${styles.statCard}`}>
          <p className="text-xs text-muted" style={{ marginBottom: '6px' }}>Total Applications</p>
          <span className={styles.statNum}>{jobs.length}</span>
        </div>
        <div className={`card ${styles.statCard}`}>
          <p className="text-xs text-muted" style={{ marginBottom: '6px' }}>Avg. ATS Score</p>
          <span className={styles.statNum} style={{ color: avgAts >= 75 ? 'var(--success-used)' : avgAts >= 60 ? 'var(--warning-used)' : 'var(--danger-used)' }}>{avgAts}%</span>
        </div>
        <div className={`card ${styles.statCard}`}>
          <p className="text-xs text-muted" style={{ marginBottom: '6px' }}>This Week</p>
          <span className={styles.statNum}>{jobs.filter(j => {
            const d = new Date(j.date)
            const now = new Date()
            return (now.getTime() - d.getTime()) < 7 * 24 * 60 * 60 * 1000
          }).length}</span>
        </div>
        <div className={`card ${styles.statCard}`}>
          <p className="text-xs text-muted" style={{ marginBottom: '6px' }}>High ATS (80%+)</p>
          <span className={styles.statNum} style={{ color: 'var(--success-used)' }}>
            {jobs.filter(j => j.ats_score >= 80).length}
          </span>
        </div>
      </div>

      {/* Jobs list */}
      <div className={styles.section}>
        <h3 style={{ marginBottom: '1rem' }}>Recent Applications</h3>

        {loading ? (
          <div className={styles.jobsList}>
            {[1,2,3].map(i => (
              <div key={i} className="card" style={{ height: '96px' }}>
                <div className="skeleton" style={{ height: '16px', width: '40%', marginBottom: '8px' }}/>
                <div className="skeleton" style={{ height: '12px', width: '25%' }}/>
              </div>
            ))}
          </div>
        ) : jobs.length === 0 ? (
          <div className={styles.empty}>
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" style={{ color: 'var(--text-muted)', marginBottom: '12px' }}>
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
            </svg>
            <p style={{ marginBottom: '1rem', color: 'var(--text-secondary)' }}>No applications yet.</p>
            <Link href="/dashboard/new">
              <button className="btn btn-primary btn-sm">Create your first one</button>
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
