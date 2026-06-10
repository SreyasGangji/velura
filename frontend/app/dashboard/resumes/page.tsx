'use client'

import { useState, useEffect, useRef } from 'react'
import Link from 'next/link'
import { apiGet } from '@/lib/api'
import styles from './resumes.module.css'

interface ResumeFile {
  id: string
  name: string
  type: 'resume' | 'cover_letter'
  uploadedAt: string
  size: number
}

function FileTypeBadge({ type }: { type: 'resume' | 'cover_letter' }) {
  const cls = type === 'resume' ? 'badge-success' : 'badge-warning'
  const label = type === 'resume' ? 'Resume' : 'Cover Letter'
  return <span className={`badge ${cls}`}>{label}</span>
}

function formatFileSize(bytes: number): string {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i]
}

function formatDate(dateString: string): string {
  return new Date(dateString).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric'
  })
}

function ResumeCard({ file }: { file: ResumeFile }) {
  return (
    <div className={`${styles.fileCard} card`}>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
        <div className="flex items-center gap-3">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: '2rem', height: '2rem', borderRadius: '8px', background: 'rgba(48,87,156,0.12)', flexShrink: 0 }}>
            {file.type === 'resume' ? (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 2h16a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            ) : (
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 2h16a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4z"/><polyline points="14 2 14 8 20 8"/><line x1="14" y1="8" x2="20" y2="8"/><line x1="10" y1="12" x2="14" y2="12"/><line x1="10" y1="16" x2="14" y2="16"/></svg>
            )}
          </div>
          <div>
            <h4 style={{ margin: 0, color: 'var(--text-primary)' }}>{file.name}</h4>
            <div className="flex items-center gap-2" style={{ marginTop: '4px' }}>
              <FileTypeBadge type={file.type} />
              <span className="text-xs text-muted">{formatFileSize(file.size)}</span>
            </div>
          </div>
        </div>
        <div className="text-xs text-muted">
          {formatDate(file.uploadedAt)}
        </div>
      </div>

    </div>
  )
}

export default function ResumesPage() {
  const [files, setFiles] = useState<ResumeFile[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploadStatus, setUploadStatus] = useState('Uploading...')
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    // Fetch user's resume files from API
    apiGet('/api/resumes')
      .then(async (r) => {
        if (!r.ok) {
          throw new Error(`HTTP error! status: ${r.status}`)
        }
        const data = await r.json()
        setFiles(data.files || [])
        setLoading(false)
      })
      .catch((err) => {
        console.error('Failed to fetch resume files:', err)
        setError('Failed to load resume files. Please try again later.')
        setLoading(false)
      })
  }, [])

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    const ext = file.name.split('.').pop()?.toLowerCase()
    if (!['tex', 'pdf', 'docx'].includes(ext ?? '')) {
      alert('Please upload a .pdf, .docx, or .tex file')
      return
    }

    const isConversion = ext === 'pdf' || ext === 'docx'
    setUploading(true)
    setUploadProgress(0)
    setUploadStatus(isConversion ? 'Converting to LaTeX...' : 'Uploading...')

    const formData = new FormData()
    formData.append('file', file)

    try {
      // Slower progress for PDF/DOCX — AI conversion takes 10-30s
      const tickMs = isConversion ? 1200 : 120
      const tickStep = isConversion ? 4 : 10
      const progressInterval = setInterval(() => {
        setUploadProgress(prev => Math.min(prev + tickStep, 85))
      }, tickMs)

      const response = await fetch('/api/resumes/upload', {
        method: 'POST',
        body: formData,
      })

      clearInterval(progressInterval)

      if (!response.ok) {
        throw new Error(`Upload failed: ${response.statusText}`)
      }

      const result = await response.json()

      // Add the new file to the list
      setFiles(prev => [result.file, ...prev])
      setUploadProgress(100)
      setUploadStatus('Done!')

      // Reset form
      e.target.value = ''
      setUploadSuccess(`"${file.name}" uploaded successfully and set as your base resume.`)
    } catch (err) {
      console.error('Upload error:', err)
      alert('Upload failed: ' + (err as Error).message)
    } finally {
      setUploading(false)
      setUploadProgress(0)
      setUploadStatus('Uploading...')
    }
  }

  return (
    <div className={styles.root}>
      {/* Header */}
      <div className={styles.header}>
        <Link href="/dashboard">
          <button className="btn btn-ghost">← Back to Dashboard</button>
        </Link>
        <h1>My Resume Files</h1>
        <p className="text-muted">
          Upload and manage your base resume and cover letter LaTeX templates.
        </p>
      </div>

      {error && (
        <div className={styles.errorAlert}>
          <p>{error}</p>
        </div>
      )}

      {/* Upload Section */}
      <div className={styles.uploadSection}>
        <div className={`card ${styles.uploadCard}`}>
          <div className="flex flex-col items-center gap-4">
            {uploading ? (
              <div className="flex flex-col items-center gap-3">
                <div className="progress-track w-full">
                  <div className="progress-fill progress-brand" style={{ width: `${uploadProgress}%` }}></div>
                </div>
                <p className="text-sm text-muted">{uploadStatus}</p>
              </div>
            ) : (
              <>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: '3rem', height: '3rem', borderRadius: '10px', background: 'rgba(48,87,156,0.18)' }}>
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                </div>
                <h3>Upload Your Resume</h3>
                <p className="text-xs text-muted">
                  Upload your resume as PDF, DOCX, or LaTeX — we'll convert it automatically.
                </p>
              </>
            )}
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.tex"
              onChange={handleFileUpload}
              style={{ display: 'none' }}
              disabled={uploading}
            />
            <button
              className={`btn btn-primary ${uploading ? 'btn-disabled' : ''}`}
              disabled={uploading}
              onClick={() => fileInputRef.current?.click()}
            >
              {uploading ? 'Uploading...' : 'Choose File'}
            </button>
            <p className="text-xs text-muted">
              PDF and DOCX are converted to LaTeX automatically. Max size: 5MB
            </p>
          </div>
        </div>
      </div>

      {uploadSuccess && (
        <div style={{ background: 'rgba(91,184,232,0.12)', border: '1px solid rgba(91,184,232,0.3)', borderRadius: '8px', padding: '0.75rem 1rem', color: 'var(--text-primary)', fontSize: '0.875rem', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span>{uploadSuccess}</span>
          <button onClick={() => setUploadSuccess(null)} style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--text-secondary)', fontSize: '1rem', lineHeight: 1 }}>✕</button>
        </div>
      )}

      {/* Files List */}
      <div className={styles.filesSection}>
        <h2>Your Files</h2>

        {loading ? (
          <div className={styles.filesList}>
            {[1,2,3].map(i => (
              <div key={i} className={`${styles.fileCard} card`}>
                <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between' }}>
                  <div className="flex items-center gap-3">
                    <div className="skeleton" style={{ width: '2rem', height: '2rem', borderRadius: '8px', flexShrink: 0 }}></div>
                    <div>
                      <div className="skeleton" style={{ width: '120px', height: '16px', marginBottom: '4px' }}></div>
                      <div className="flex gap-2" style={{ marginTop: '4px' }}>
                        <div className="skeleton" style={{ width: '40px', height: '12px' }}></div>
                        <div className="skeleton" style={{ width: '30px', height: '10px' }}></div>
                      </div>
                    </div>
                  </div>
                  <div className="skeleton" style={{ width: '80px', height: '14px' }}></div>
                </div>
              </div>
            ))}
          </div>
        ) : files.length === 0 ? (
          <div className={styles.emptyState}>
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" style={{ color: 'var(--text-muted)', marginBottom: '16px' }}>
              <path d="M4 2h16a2 2 0 0 1-2 2v16a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4z"/>
            </svg>
            <p style={{ marginBottom: '1rem', color: 'var(--text-secondary)' }}>
              No resume files uploaded yet. Upload your base resume and cover letter templates to get started.
            </p>
          </div>
        ) : (
          <div className={styles.filesList}>
            {files.map(file => <ResumeCard key={file.id} file={file} />)}
          </div>
        )}
      </div>
    </div>
  )
}