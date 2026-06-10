'use client'

import { useState, useEffect } from 'react'
import { useTheme } from '@/lib/theme'
import { useRouter } from 'next/navigation'
import { createClient } from '@/lib/supabase'
import styles from './login.module.css'

export default function LoginPage() {
  const { theme, toggleTheme } = useTheme()
  const router = useRouter()
  const supabase = createClient()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [isSignUp, setIsSignUp] = useState(false)
  // For sign up, we might want to confirm password
  const [confirmPassword, setConfirmPassword] = useState('')
  // For sign up success message
  const [showSuccessMessage, setShowSuccessMessage] = useState(false)

  // Check session on load and redirect if already logged in
  useEffect(() => {
    const checkSession = async () => {
      const {
        data: { session },
      } = await supabase.auth.getSession()
      if (session) {
        router.push('/dashboard')
      }
    }
    checkSession()
  }, [router, supabase])

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    const { data, error: signInError } = await supabase.auth.signInWithPassword({
      email,
      password,
    })

    if (signInError) {
      setError(signInError.message)
      setLoading(false)
    } else {
      // Sign in successful
      setLoading(false)
      router.push('/dashboard')
    }
  }

  const handleSignUp = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    if (password !== confirmPassword) {
      setError('Passwords do not match')
      setLoading(false)
      return
    }

    const { data, error: signUpError } = await supabase.auth.signUp({
      email,
      password,
      // Optionally, you can add metadata
      // data: { ... },
    })

    if (signUpError) {
      setError(signUpError.message)
      setLoading(false)
    } else {
      // Sign up successful, but we need to wait for email confirmation
      // If email confirmation is enabled, we show a message
      setLoading(false)
      setShowSuccessMessage(true)
      // Clear the form
      setEmail('')
      setPassword('')
      setConfirmPassword('')
    }
  }

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)

    const { error: resetError } = await supabase.auth.resetPasswordForEmail(email, {
      // If you have configured a redirect URL for password reset, you can add it here
      // redirectTo: `${window.location.origin}/update-password`,
    })

    if (resetError) {
      setError(resetError.message)
    } else {
      setError('Password reset email sent! Please check your inbox.')
    }
    setLoading(false)
  }

  if (showSuccessMessage) {
    return (
      <div className={styles.root}>
        {/* Theme toggle */}
        <button className={styles.themeBtn} onClick={toggleTheme} aria-label="Toggle theme">
          {theme === 'dark' ? (
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="12" cy="12" r="5"/>
              <line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/>
              <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/>
              <line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/>
              <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>
            </svg>
          ) : (
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
            </svg>
          )}
        </button>

        {/* Blobs */}
        <div className={styles.blob1} />
        <div className={styles.blob2} />
        <div className={styles.blob3} />

        {/* Card */}
        <div className={styles.card}>
          <div className={styles.logo}>
            <div className={styles.logoMark}>
              <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
                <rect width="28" height="28" rx="8" fill="#30579C"/>
                <path d="M7 9h9M7 14h14M7 19h11" stroke="#fff" strokeWidth="2" strokeLinecap="round"/>
                <circle cx="21" cy="9" r="2.5" fill="#5BB8E8"/>
              </svg>
            </div>
            <span className={styles.logoText}>Velura</span>
          </div>

          <h1 className={styles.heading}>Check your email</h1>
          <p className={styles.sub}>
            We've sent a confirmation link to <strong>{email}</strong>. Please check your inbox and click the link to confirm your account.
          </p>

          <button
            type="button"
            className="btn btn-primary"
            style={{ width: '100%', justifyContent: 'center', padding: '0.75rem', fontSize: '1rem' }}
            onClick={() => {
              setShowSuccessMessage(false)
              setIsSignUp(false)
            }}
          >
            Go back to sign in
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className={styles.root}>
      {/* Theme toggle */}
      <button className={styles.themeBtn} onClick={toggleTheme} aria-label="Toggle theme">
        {theme === 'dark' ? (
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <circle cx="12" cy="12" r="5"/>
            <line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/>
            <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/>
            <line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/>
            <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>
          </svg>
        ) : (
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
          </svg>
        )}
      </button>

      {/* Blobs */}
      <div className={styles.blob1} />
      <div className={styles.blob2} />
      <div className={styles.blob3} />

      {/* Card */}
      <div className={styles.card}>
        <div className={styles.logo}>
          <div className={styles.logoMark}>
            <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
              <rect width="28" height="28" rx="8" fill="#30579C"/>
              <path d="M7 9h9M7 14h14M7 19h11" stroke="#fff" strokeWidth="2" strokeLinecap="round"/>
              <circle cx="21" cy="9" r="2.5" fill="#5BB8E8"/>
            </svg>
          </div>
          <span className={styles.logoText}>Velura</span>
        </div>

        <h1 className={styles.heading}>
          {isSignUp ? 'Create your account' : 'Welcome back.'}
        </h1>
        <p className={styles.sub}>
          {isSignUp
            ? 'Join Velura to start tailoring your resume for every job application.'
            : 'Sign in to your Velura account.'}
        </p>

        {error && <div className={styles.errorMsg}>{error}</div>}

        <form onSubmit={isSignUp ? handleSignUp : handleSignIn} className={styles.form}>
          <div>
            <label className={styles.label}>Email</label>
            <input
              className="input"
              type="email"
              placeholder="you@domain.com"
              value={email}
              onChange={e => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
          </div>
          <div>
            <label className={styles.label}>Password</label>
            <input
              className="input"
              type="password"
              placeholder="••••••••"
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
              minLength={6}
              autoComplete="current-password"
            />
          </div>
          {isSignUp && (
            <div>
              <label className={styles.label}>Confirm Password</label>
              <input
                className="input"
                type="password"
                placeholder="••••••••"
                value={confirmPassword}
                onChange={e => setConfirmPassword(e.target.value)}
                required
                minLength={6}
                autoComplete="new-password"
              />
            </div>
          )}
          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: '100%', justifyContent: 'center', padding: '0.75rem', fontSize: '1rem' }}
            disabled={loading}
          >
            {loading ? (isSignUp ? 'Creating account...' : 'Signing in...') : isSignUp ? 'Create account' : 'Sign in'}
          </button>
        </form>

        {/* Alternative action */}
        <div className={styles.footer}>
          <p>
            {isSignUp ? 'Already have an account?' : "Don't have an account?"}
            <button
              type="button"
              onClick={() => setIsSignUp(!isSignUp)}
              className={styles.toggleLink}
            >
              {isSignUp ? 'Sign in' : 'Sign up'}
            </button>
          </p>
          {!isSignUp && (
            <p>
              <button
                type="button"
                onClick={handleResetPassword}
                className={styles.toggleLink}
              >
                Forgot password?
              </button>
            </p>
          )}
        </div>
      </div>

      {/* Feature pills */}
      <div className={styles.pills}>
        <span className={styles.pill}>⚡ LaTeX-quality output</span>
        <span className={styles.pill}>🎯 Smart ATS scoring</span>
        <span className={styles.pill}>🛡️ No hallucinations</span>
        <span className={styles.pill}>📄 Resume + Cover Letter</span>
      </div>
    </div>
  )
}