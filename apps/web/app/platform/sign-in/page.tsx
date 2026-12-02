'use client'

import { FormEvent, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { ArrowLeft, Crown, LockKeyhole, Mail } from 'lucide-react'
import { api } from '@/lib/api'

export default function PlatformSignInPage() {
  const router = useRouter()
  const [email, setEmail] = useState('k.bharath6474@gmail.com')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await api.loginPlatform(email.trim(), password)
      router.replace('/platform')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Unable to sign in to the platform.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f5f7fb] px-5 py-10 text-slate-900">
      <section className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-7 shadow-[0_20px_70px_rgba(15,23,42,.08)] sm:p-9">
        <Link href="/" className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-indigo-700"><ArrowLeft className="h-4 w-4" /> EDU_ONE home</Link>
        <div className="mt-8 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-900 text-amber-300"><Crown className="h-6 w-6" /></div>
        <p className="mt-6 text-xs font-bold uppercase tracking-[.18em] text-indigo-700">Platform administration</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight">Platform Owner sign in</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">This is a separate account from every college account. No institution code is required.</p>
        <form onSubmit={submit} className="mt-7 space-y-4">
          <label className="block">
            <span className="mb-2 block text-sm font-medium text-slate-700">Owner email</span>
            <div className="relative"><Mail className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-slate-400" /><input required type="email" maxLength={254} autoComplete="username" value={email} onChange={event => setEmail(event.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /></div>
          </label>
          <label className="block">
            <span className="mb-2 block text-sm font-medium text-slate-700">Password</span>
            <div className="relative"><LockKeyhole className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-slate-400" /><input required type="password" maxLength={1024} autoComplete="current-password" value={password} onChange={event => setPassword(event.target.value)} placeholder="Enter your platform password" className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /></div>
          </label>
          {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <button type="submit" disabled={submitting} className="h-11 w-full rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60">{submitting ? 'Signing in...' : 'Sign in to platform'}</button>
        </form>
        <p className="mt-5 text-center text-sm text-slate-500">Setting up EDU_ONE for the first time? <Link href="/platform/setup" className="font-semibold text-indigo-700 hover:text-indigo-900">Create the initial Owner account</Link></p>
        <p className="mt-5 text-center text-xs leading-5 text-slate-400">Privileged access. All platform authorization actions are audited.</p>
      </section>
    </main>
  )
}
