'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { apiGet } from '@/lib/api'
import styles from './analytics.module.css'

interface Job {
  id: string
  company: string
  title: string
  date: string
  ats_score: number
  status: string
}

interface AnalyticsData {
  total: number
  avgAts: number
  thisWeek: number
  highAts: number
  topCompanies: { name: string; count: number }[]
  topRoles: { name: string; count: number }[]
  weeklyActivity: number[]
  weekLabels: string[]
  avgGrade: string
}

function computeAnalytics(jobs: Job[]): AnalyticsData {
  const now = new Date()
  const weekStart = new Date(now)
  weekStart.setDate(now.getDate() - 7)

  const total = jobs.length
  const avgAts = total ? Math.round(jobs.reduce((s, j) => s + (j.ats_score || 0), 0) / total) : 0
  const thisWeek = jobs.filter(j => new Date(j.date) >= weekStart).length
  const highAts = jobs.filter(j => j.ats_score >= 80).length

  const companyCounts: Record<string, number> = {}
  const roleCounts: Record<string, number> = {}
  jobs.forEach(j => {
    companyCounts[j.company] = (companyCounts[j.company] || 0) + 1
    roleCounts[j.title] = (roleCounts[j.title] || 0) + 1
  })

  const topCompanies = Object.entries(companyCounts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([name, count]) => ({ name, count }))

  const topRoles = Object.entries(roleCounts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6)
    .map(([name, count]) => ({ name, count }))

  // Weekly activity — last 8 weeks
  const weekly = Array(8).fill(0)
  const labels: string[] = []
  for (let w = 7; w >= 0; w--) {
    const wStart = new Date(now)
    wStart.setDate(now.getDate() - w * 7)
    const wEnd = new Date(wStart)
    wEnd.setDate(wStart.getDate() + 7)
    weekly[7 - w] = jobs.filter(j => {
      const d = new Date(j.date)
      return d >= wStart && d < wEnd
    }).length
    labels.push(wStart.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }))
  }

  const avgGrade = avgAts >= 85 ? 'A' : avgAts >= 75 ? 'B' : avgAts >= 65 ? 'C' : avgAts >= 50 ? 'D' : 'F'

  return { total, avgAts, thisWeek, highAts, topCompanies, topRoles, weeklyActivity: weekly, weekLabels: labels, avgGrade }
}

const gradeColors: Record<string, string> = {
  A: 'var(--success-used)', B: 'var(--highlight-used)',
  C: 'var(--warning-used)', D: 'var(--danger-used)', F: 'var(--danger-used)'
}

export default function AnalyticsPage() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    apiGet('/api/jobs')
      .then(r => r.json())
      .then(data => { setJobs(data.jobs || []); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  if (loading) return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2>Analytics</h2>
      </div>
      <div className={styles.grid}>
        {[1,2,3,4].map(i => (
          <div key={i} className={`${styles.statCard} skeleton`} style={{ height: 88 }} />
        ))}
      </div>
    </div>
  )

  if (!jobs.length) return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2>Analytics</h2>
        <p className="text-muted">Track your application performance over time.</p>
      </div>
      <div className={styles.emptyState}>
        <p style={{ marginBottom: 12 }}>No applications yet.</p>
        <Link href="/dashboard/new" className="btn btn-primary btn-sm">Create your first application</Link>
      </div>
    </div>
  )

  const d = computeAnalytics(jobs)
  const maxWeekly = Math.max(...d.weeklyActivity, 1)

  return (
    <div className={styles.root}>
      <div className={styles.header}>
        <h2>Analytics</h2>
        <p className="text-muted">Application performance across {d.total} tailored resume{d.total !== 1 ? 's' : ''}.</p>
      </div>

      {/* Key stats */}
      <div className={styles.grid}>
        <div className={styles.statCard}>
          <div className={styles.statValue}>{d.total}</div>
          <div className={styles.statLabel}>Total applications</div>
        </div>
        <div className={styles.statCard}>
          <div className={styles.statValue} style={{ color: d.avgAts >= 80 ? 'var(--success-used)' : d.avgAts >= 65 ? 'var(--warning-used)' : 'var(--danger-used)' }}>
            {d.avgAts}%
          </div>
          <div className={styles.statLabel}>Average ATS score</div>
        </div>
        <div className={styles.statCard}>
          <div className={styles.statValue}>{d.thisWeek}</div>
          <div className={styles.statLabel}>Applications this week</div>
        </div>
        <div className={styles.statCard}>
          <div className={styles.statValue} style={{ color: 'var(--success-used)' }}>{d.highAts}</div>
          <div className={styles.statLabel}>High ATS (80%+)</div>
        </div>
      </div>

      {/* Weekly activity chart */}
      <div className={styles.section}>
        <div className={styles.chartCard}>
          <p className={styles.sectionTitle}>Applications per week</p>
          <div className={styles.weekChart}>
            {d.weeklyActivity.map((count, i) => (
              <div key={i} style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                <div
                  className={styles.weekBar}
                  style={{ height: `${(count / maxWeekly) * 80}px` }}
                  title={`${count} application${count !== 1 ? 's' : ''}`}
                />
              </div>
            ))}
          </div>
          <div style={{ display: 'flex', gap: 8, marginTop: 4 }}>
            {d.weekLabels.map((l, i) => (
              <div key={i} style={{ flex: 1 }}>
                <p className={styles.weekLabel}>{l}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Top companies + roles */}
      <div className={`${styles.section} ${styles.twoCol}`}>
        <div className={styles.chartCard}>
          <p className={styles.sectionTitle}>Top companies</p>
          {d.topCompanies.length === 0 ? (
            <p className="text-xs text-muted">No data yet</p>
          ) : d.topCompanies.map((c, i) => (
            <div key={i} className={styles.barRow}>
              <span className={styles.barLabel} title={c.name}>{c.name}</span>
              <div className={styles.barTrack}>
                <div
                  className={styles.barFill}
                  style={{ width: `${(c.count / d.topCompanies[0].count) * 100}%` }}
                />
              </div>
              <span className={styles.barValue}>{c.count}</span>
            </div>
          ))}
        </div>

        <div className={styles.chartCard}>
          <p className={styles.sectionTitle}>Top roles</p>
          {d.topRoles.length === 0 ? (
            <p className="text-xs text-muted">No data yet</p>
          ) : d.topRoles.map((r, i) => (
            <div key={i} className={styles.barRow}>
              <span className={styles.barLabel} title={r.name}>{r.name}</span>
              <div className={styles.barTrack}>
                <div
                  className={styles.barFill}
                  style={{ width: `${(r.count / d.topRoles[0].count) * 100}%`, background: 'var(--highlight-used)' }}
                />
              </div>
              <span className={styles.barValue}>{r.count}</span>
            </div>
          ))}
        </div>
      </div>

      {/* ATS grade distribution */}
      <div className={styles.section}>
        <div className={styles.chartCard}>
          <p className={styles.sectionTitle}>ATS grade distribution</p>
          {(['A', 'B', 'C', 'D', 'F'] as const).map(grade => {
            const min = grade === 'A' ? 80 : grade === 'B' ? 65 : grade === 'C' ? 50 : grade === 'D' ? 35 : 0
            const max = grade === 'A' ? 100 : grade === 'B' ? 79 : grade === 'C' ? 64 : grade === 'D' ? 49 : 34
            const count = jobs.filter(j => j.ats_score >= min && j.ats_score <= max).length
            const pct = d.total ? Math.round((count / d.total) * 100) : 0
            return (
              <div key={grade} className={styles.barRow}>
                <div
                  className={styles.grade}
                  style={{ background: gradeColors[grade] + '22', color: gradeColors[grade] }}
                >
                  {grade}
                </div>
                <div className={styles.barTrack} style={{ flex: 1 }}>
                  <div
                    className={styles.barFill}
                    style={{ width: `${pct}%`, background: gradeColors[grade] }}
                  />
                </div>
                <span className={styles.barValue}>{count}</span>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
