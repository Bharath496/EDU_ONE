'use client'

import { FormEvent, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Building2, LockKeyhole, Mail, UserRound } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'

const positions = ['Student', 'Parent', 'Faculty', 'Principal', 'Vice Principal', 'Exam Cell', 'Accounts', 'Librarian', 'Placement Officer', 'HR', 'Admissions', 'Hostel Warden', 'Transport Coordinator', 'Support Staff', 'Staff']

export default function InstitutionalSignUpPage() {
  const router = useRouter()
  const [form, setForm] = useState({ institution_code: '', full_name: '', email: '', password: '', requested_role: 'Student' })
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    setSuccess('')
    setSubmitting(true)
    try {
      const result = await api.registerInstitutionalAccount({ ...form, institution_code: form.institution_code.trim().toUpperCase(), full_name: form.full_name.trim(), email: form.email.trim().toLowerCase() })
      setSuccess(result.message || 'Registration submitted for approval.')
      window.setTimeout(() => router.replace('/auth/sign-in'), 2200)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Unable to submit registration. Check the institution code and try again.')
    } finally { setSubmitting(false) }
  }
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-950 px-4 py-8 text-white">
      <Card className="w-full max-w-lg border-slate-800 bg-slate-900 text-white"><CardContent className="p-6 sm:p-8">
        <Link href="/" className="mb-6 inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"><ArrowLeft className="h-4 w-4" /> Back to EDU_ONE</Link>
        <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500/15 text-indigo-300"><Building2 className="h-6 w-6" /></div>
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-indigo-300">New institutional account</p>
        <h1 className="mt-2 text-2xl font-bold">Create your account</h1>
        <p className="mt-2 text-sm leading-6 text-slate-400">Choose your requested position. An institution administrator must approve your request before you can sign in.</p>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <label className="block"><span className="mb-2 block text-sm font-medium">Institution code</span><div className="relative"><Building2 className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required minLength={2} maxLength={40} value={form.institution_code} onChange={e => setForm({ ...form, institution_code: e.target.value })} placeholder="Institution code" className="h-11 w-full rounded-xl border border-slate-700 bg-slate-950 pl-10 pr-3 text-sm outline-none focus:border-indigo-400" /></div></label>
          <label className="block"><span className="mb-2 block text-sm font-medium">Full name</span><div className="relative"><UserRound className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required minLength={2} maxLength={160} autoComplete="name" value={form.full_name} onChange={e => setForm({ ...form, full_name: e.target.value })} placeholder="Your full name" className="h-11 w-full rounded-xl border border-slate-700 bg-slate-950 pl-10 pr-3 text-sm outline-none focus:border-indigo-400" /></div></label>
          <label className="block"><span className="mb-2 block text-sm font-medium">Email address</span><div className="relative"><Mail className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required type="email" maxLength={254} autoComplete="email" value={form.email} onChange={e => setForm({ ...form, email: e.target.value })} placeholder="name@example.com" className="h-11 w-full rounded-xl border border-slate-700 bg-slate-950 pl-10 pr-3 text-sm outline-none focus:border-indigo-400" /></div></label>
          <label className="block"><span className="mb-2 block text-sm font-medium">Position requested</span><select value={form.requested_role} onChange={e => setForm({ ...form, requested_role: e.target.value })} className="h-11 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 text-sm outline-none focus:border-indigo-400">{positions.map(position => <option key={position} value={position}>{position}</option>)}</select></label>
          <label className="block"><span className="mb-2 block text-sm font-medium">Password</span><div className="relative"><LockKeyhole className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required type="password" minLength={12} maxLength={1024} autoComplete="new-password" value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} placeholder="At least 12 characters" className="h-11 w-full rounded-xl border border-slate-700 bg-slate-950 pl-10 pr-3 text-sm outline-none focus:border-indigo-400" /></div></label>
          {error && <p role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-200">{error}</p>}
          {success && <p role="status" className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200">{success}</p>}
          <Button type="submit" disabled={submitting || !!success} className="w-full bg-white text-slate-950 hover:bg-slate-100">{submitting ? 'Submitting...' : 'Submit for approval'}</Button>
        </form>
        <p className="mt-5 text-center text-sm text-slate-400">Already registered? <Link href="/auth/sign-in" className="font-semibold text-indigo-300">Sign in</Link></p>
      </CardContent></Card>
    </main>
  )
}
