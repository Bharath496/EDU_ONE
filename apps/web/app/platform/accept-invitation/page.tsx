'use client'

import { FormEvent, useEffect, useState } from 'react'
import Link from 'next/link'
import { CheckCircle2, KeyRound } from 'lucide-react'
import { api } from '@/lib/api'

function InvitationForm() {
  const [token, setToken] = useState('')
  const [details, setDetails] = useState<any>(null)
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [accepted, setAccepted] = useState(false)

  useEffect(() => {
    let live = true
    const fragmentToken = new URLSearchParams(window.location.hash.replace(/^#/, '')).get('token')
    const legacyQueryToken = new URLSearchParams(window.location.search).get('token')
    const invitationToken = fragmentToken || legacyQueryToken || ''
    if (window.location.hash || legacyQueryToken) {
      // Remove the single-use credential from the address bar and browser history after reading it.
      window.history.replaceState(null, '', window.location.pathname)
    }
    setToken(invitationToken)
    if (!invitationToken) { setError('Invitation token is missing.'); setLoading(false); return }
    api.verifyCollegeAdminInvitation(invitationToken).then(data => { if (live) setDetails(data) }).catch((err: any) => {
      if (live) setError(err?.response?.data?.detail || 'This invitation is invalid or has expired.')
    }).finally(() => { if (live) setLoading(false) })
    return () => { live = false }
  }, [])

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    if (password !== confirm) { setError('The passwords do not match.'); return }
    setSubmitting(true)
    try {
      await api.acceptCollegeAdminInvitation(token, password)
      setAccepted(true)
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to accept this invitation.') }
    finally { setSubmitting(false) }
  }

  if (loading) return <p className="text-sm text-slate-500">Verifying invitation...</p>
  if (accepted) return <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5"><CheckCircle2 className="h-7 w-7 text-emerald-700" /><h2 className="mt-3 font-semibold text-emerald-900">Administrator account activated</h2><p className="mt-2 text-sm text-emerald-800">Institution: {details?.institution_name}</p><p className="mt-1 text-sm text-emerald-800">Institution code: <strong>{details?.institution_code}</strong></p><p className="mt-2 text-sm text-emerald-800">Use this code and your new password on the institutional sign-in page.</p><Link href="/auth/sign-in" className="mt-4 inline-block rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white">Go to institutional sign in</Link></div>

  return <>{details && <div className="mb-5 rounded-xl bg-slate-50 p-4 text-sm"><p className="font-semibold">{details.institution_name}</p><p className="mt-1 text-slate-500">{details.name} · {details.email}</p><p className="mt-1 text-xs text-slate-400">Institution code: {details.institution_code}</p></div>}
    <form onSubmit={submit} className="space-y-4">
      <label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700">Create password</span><input required minLength={8} maxLength={1024} pattern="(?=.*[A-Z])(?=.*[a-z])(?=.*[0-9])(?=.*[^A-Za-z0-9\\s]).{8,}" title="At least 8 characters, including uppercase, lowercase, a number and a special character." type="password" autoComplete="new-password" value={password} onChange={event => setPassword(event.target.value)} className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-indigo-600" placeholder="At least 8 characters" /></label>
      <label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700">Confirm password</span><input required minLength={8} maxLength={1024} type="password" autoComplete="new-password" value={confirm} onChange={event => setConfirm(event.target.value)} className="h-11 w-full rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-indigo-600" /></label>
      {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      <button type="submit" disabled={submitting || !details} className="h-11 w-full rounded-xl bg-indigo-700 px-4 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60">{submitting ? 'Activating account...' : 'Create administrator account'}</button>
    </form>
  </>
}

export default function AcceptInvitationPage() {
  return <main className="flex min-h-screen items-center justify-center bg-[#f5f7fb] px-5 py-10 text-slate-900"><section className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-7 shadow-sm sm:p-9"><div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700"><KeyRound className="h-6 w-6" /></div><p className="mt-6 text-xs font-bold uppercase tracking-[.18em] text-indigo-700">College administrator setup</p><h1 className="mt-2 text-2xl font-semibold">Accept your invitation</h1><p className="mt-2 text-sm leading-6 text-slate-500">Create your institution administrator password. This invitation can only be used once.</p><div className="mt-6"><InvitationForm /></div></section></main>
}
