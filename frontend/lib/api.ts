/**
 * Authenticated API client — automatically attaches Supabase Bearer token.
 * Use instead of raw fetch() for all /api/* calls.
 */
import { createClient } from '@/lib/supabase'

async function getAuthHeaders(): Promise<HeadersInit> {
  try {
    const supabase = createClient()
    const { data: { session } } = await supabase.auth.getSession()
    if (session?.access_token) {
      return {
        'Authorization': `Bearer ${session.access_token}`,
        'Content-Type': 'application/json',
      }
    }
  } catch (_) { /* no-op in dev */ }
  return { 'Content-Type': 'application/json' }
}

export async function apiFetch(
  path: string,
  options: RequestInit = {},
): Promise<Response> {
  const authHeaders = await getAuthHeaders()
  return fetch(path, {
    ...options,
    headers: {
      ...authHeaders,
      ...(options.headers || {}),
    },
  })
}

export async function apiGet(path: string): Promise<Response> {
  return apiFetch(path, { method: 'GET' })
}

export async function apiPost(path: string, body: unknown): Promise<Response> {
  return apiFetch(path, {
    method: 'POST',
    body: JSON.stringify(body),
  })
}
