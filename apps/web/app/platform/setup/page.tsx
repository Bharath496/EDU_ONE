'use client'

import { FormEvent, useEffect, useState } from 'react'
import Link from 'next/link'
import { ArrowLeft, CheckCircle2, Crown, LockKeyhole, Mail, ShieldCheck, UserRound } from 'lucide-react'
import { api } from '@/lib/api'

export default function PlatformOwnerSetupPage() {
  const [setupToken, setSetupToken] = useState('')
  const [available, setAvailable] = useState<boolean | null>(null)
  const [ownerEmail, setOwnerEmail] = useState('')
  const [checking, setChecking] = useState(true)
  const [fullName, setFullName] = useState('Bharath')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [created, setCreated] = useState(false)

  useEffect(() => {
    let active = true
    const key = new URLSearchParams(window.location.hash.slice(1)).get('key')
    if (key) {
      setSetupToken(key)
      // The setup key is sent only in the POST body, never kept in the address bar.
      window.history.replaceState(null, '', window.location.pathname + window.location.search)
    }

    api.getPlatformBootstrapStatus()
      .then((status) => {
        if (active) {
          setAvailable(status.available)
          setOwnerEmail(status.owner_email)
        }
      })
      .catch(() => {
        if (active) setError('Unable to check owner setup status. Please refresh and try again.')
      })
      .finally(() => {
        if (active) setChecking(false)
      })

    return () => { active = false }
  }, [])

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    if (!setupToken) {
      setError('Open the secure one-time setup link provided for the initial Platform Owner.')
      return
    }
    if (password !== confirmPassword) {
      setError('The passwords do not match.')
      return
    }

    setSubmitting(true)
    try {
      await api.bootstrapPlatformOwner({
        setup_token: setupToken,
        email: ownerEmail,
        full_name: fullName.trim(),
        password,
      })
      setCreated(true)
      setSetupToken('')
      setPassword('')
      setConfirmPassword('')
      setAvailable(false)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Unable to create the Platform Owner account.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f5f7fb] px-5 py-10 text-slate-900">
      <section className="w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-7 shadow-[0_20px_70px_rgba(15,23,42,.08)] sm:p-9">
        <Link href="/platform/sign-in" className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-indigo-700"><ArrowLeft className="h-4 w-4" /> Back to owner sign in</Link>

        <div className="mt-8 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-900 text-amber-300"><Crown className="h-6 w-6" /></div>
        <p className="mt-6 text-xs font-bold uppercase tracking-[.18em] text-indigo-700">One-time platform setup</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">Create the Platform Owner account</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">This creates the first platform-level account. It does not create a college account or change existing college data.</p>

        {checking ? (
          <div className="mt-7 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">Checking whether first-time setup is available...</div>
        ) : created ? (
          <div className="mt-7 space-y-4">
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
              <div className="flex items-center gap-2 font-semibold text-emerald-800"><CheckCircle2 className="h-5 w-5" /> Owner account created</div>
              <p className="mt-2 text-sm leading-6 text-emerald-800">Your password has been saved as a secure hash. The one-time setup is now closed. Sign in using the password you just created.</p>
            </div>
            <Link href="/platform/sign-in" className="flex h-11 w-full items-center justify-center rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white hover:bg-slate-800">Continue to owner sign in</Link>
          </div>
        ) : available === false ? (
          <div className="mt-7 rounded-2xl border border-amber-200 bg-amber-50 p-4">
            <p className="font-semibold text-amber-900">First-time setup is not available</p>
            <p className="mt-2 text-sm leading-6 text-amber-800">The initial owner may already exist, or this page was opened without the active one-time setup link. Return to the sign-in page.</p>
            <Link href="/platform/sign-in" className="mt-4 inline-flex text-sm font-semibold text-indigo-700 hover:text-indigo-900">Go to owner sign in</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="mt-7 space-y-4">
            <label className="block">
              <span className="mb-2 block text-sm font-medium text-slate-700">Owner name</span>
              <div className="relative"><UserRound className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-slate-400" /><input required minLength={2} maxLength={160} autoComplete="name" value={fullName} onChange={event => setFullName(event.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /></div>
            </label>

            <label className="block">
              <span className="mb-2 block text-sm font-medium text-slate-700">Owner email</span>
              <div className="relative"><Mail className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-slate-400" /><input type="email" value={ownerEmail} readOnly className="h-11 w-full rounded-xl border border-slate-200 bg-slate-50 pl-10 pr-3 text-sm text-slate-600" /></div>
              <span className="mt-1 block text-xs text-slate-400">This setup link is restricted to this owner email.</span>
            </label>

            <label className="block">
              <span className="mb-2 block text-sm font-medium text-slate-700">Create password</span>
              <div className="relative"><LockKeyhole className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-slate-400" /><input required type="password" minLength={8} maxLength={1024} autoComplete="new-password" value={password} onChange={event => setPassword(event.target.value)} placeholder="Create a new unique password" className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /></div>
            </label>

            <label className="block">
              <span className="mb-2 block text-sm font-medium text-slate-700">Confirm password</span>
              <input required type="password" minLength={8} maxLength={1024} autoComplete="new-password" value={confirmPassword} onChange={event => setConfirmPassword(event.target.value)} placeholder="Re-enter your password" className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600" />
            </label>

            <div className="rounded-xl bg-slate-50 p-3 text-xs leading-5 text-slate-500">
              Password must contain at least 8 characters, one uppercase letter, one lowercase letter, one number and one special character.
            </div>
            {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            <button type="submit" disabled={submitting || !setupToken} className="flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60">
              <ShieldCheck className="h-4 w-4" /> {submitting ? 'Creating owner account...' : 'Create Platform Owner account'}
            </button>
            {!setupToken && <p className="text-center text-xs text-amber-700">A secure one-time setup link is required to activate this form.</p>}
          </form>
        )}

        <p className="mt-6 text-center text-xs leading-5 text-slate-400">The password is hashed by the API. It is never displayed or stored in plain text.</p>
      </section>
    </main>
  )
}
