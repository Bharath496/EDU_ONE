'use client'

import { FormEvent, useState } from 'react'
import Link from 'next/link'
import { ArrowLeft, Building2, CheckCircle2 } from 'lucide-react'
import { api } from '@/lib/api'

const initial = {
  institution_name: '', institution_type: 'Arts and Science College', official_email: '', official_website: '',
  official_address: '', representative_name: '', representative_email: '', representative_phone: '',
  affiliation_details: '', message: '',
}

export default function ApplyInstitutionPage() {
  const [form, setForm] = useState(initial)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [reference, setReference] = useState('')

  const change = (key: keyof typeof initial, value: string) => setForm(previous => ({ ...previous, [key]: value }))
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const result = await api.submitInstitutionApplication(form)
      setReference(result.application_number)
      setForm(initial)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Unable to submit the institution application.')
    } finally { setSubmitting(false) }
  }

  const field = (key: keyof typeof initial, label: string, required = false, type = 'text') => (
    <label className="block" key={key}>
      <span className="mb-1.5 block text-sm font-medium text-slate-700">{label}{required ? ' *' : ''}</span>
      <input required={required} type={type} maxLength={key === 'official_address' ? 1000 : 254} value={form[key]} onChange={event => change(key, event.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600" />
    </label>
  )

  return (
    <main className="min-h-screen bg-[#f5f7fb] px-4 py-10 text-slate-900">
      <div className="mx-auto max-w-3xl">
        <Link href="/" className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-indigo-700"><ArrowLeft className="h-4 w-4" /> EDU_ONE home</Link>
        <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-9">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700"><Building2 className="h-6 w-6" /></div>
          <p className="mt-6 text-xs font-bold uppercase tracking-[.18em] text-indigo-700">Institution onboarding</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight">Apply to join EDU_ONE</h1>
          <p className="mt-2 text-sm leading-6 text-slate-500">Submit official institution and authorized representative details. EDU_ONE reviews every application before creating an institution workspace. Submission does not grant access or create user accounts.</p>
          {reference ? <div className="mt-7 rounded-2xl border border-emerald-200 bg-emerald-50 p-5"><CheckCircle2 className="h-6 w-6 text-emerald-700" /><h2 className="mt-3 font-semibold text-emerald-900">Application received</h2><p className="mt-1 text-sm text-emerald-800">Reference number: <strong>{reference}</strong></p><p className="mt-2 text-sm leading-6 text-emerald-800">The platform team must review and authorize this institution. No login is created at this stage.</p><button onClick={() => setReference('')} className="mt-4 rounded-lg bg-emerald-800 px-4 py-2 text-sm font-semibold text-white">Submit another application</button></div> : <form onSubmit={submit} className="mt-7 space-y-5">
            <div><h2 className="mb-3 text-sm font-semibold text-slate-900">Institution details</h2><div className="grid gap-4 sm:grid-cols-2">{field('institution_name', 'Official institution name', true)}<label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700">Institution type *</span><select required value={form.institution_type} onChange={event => change('institution_type', event.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"><option>Arts and Science College</option><option>Engineering College</option><option>University</option><option>Polytechnic</option><option>Medical / Health Sciences</option><option>Other</option></select></label>{field('official_email', 'Official institution email', true, 'email')}{field('official_website', 'Official website', false, 'url')}<div className="sm:col-span-2">{field('official_address', 'Full institution address', true)}</div>{field('affiliation_details', 'Affiliation / accreditation details')}</div></div>
            <div><h2 className="mb-3 text-sm font-semibold text-slate-900">Authorized representative</h2><div className="grid gap-4 sm:grid-cols-2">{field('representative_name', 'Full name', true)}{field('representative_email', 'Work email', true, 'email')}{field('representative_phone', 'Contact phone', true, 'tel')}</div></div>
            <label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700">Additional information</span><textarea rows={4} maxLength={2000} value={form.message} onChange={event => change('message', event.target.value)} className="w-full rounded-xl border border-slate-300 p-3 text-sm outline-none focus:border-indigo-600" placeholder="Describe your institution's requirements or onboarding context." /></label>
            <p className="text-xs leading-5 text-slate-400">By submitting, the representative confirms they are authorized to provide these details for institutional onboarding. Do not upload student records or sensitive personal data here.</p>
            {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            <button type="submit" disabled={submitting} className="h-11 w-full rounded-xl bg-indigo-700 px-4 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60">{submitting ? 'Submitting...' : 'Submit institution application'}</button>
          </form>}
        </section>
      </div>
    </main>
  )
}
