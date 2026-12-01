'use client'

import { FormEvent, useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Building2, LockKeyhole, Mail, UserRound } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'

const positions = ['Student', 'Parent', 'Faculty', 'HOD', 'Class Advisor', 'Principal', 'Vice Principal', 'Exam Cell', 'Accounts', 'Librarian', 'Placement Officer', 'HR', 'Admissions', 'Hostel Warden', 'Transport Coordinator', 'Support Staff', 'Staff']
type Options = {
  departments: Array<{ id: string; code: string; name: string }>
  programmes: Array<{ id: string; department_id: string; name: string; duration_semesters: number }>
  classes: Array<{ id: string; department_id: string; programme_id: string | null; code: string; name: string; semester: number }>
}
const emptyOptions: Options = { departments: [], programmes: [], classes: [] }

export default function InstitutionalSignUpPage() {
  const router = useRouter()
  const [form, setForm] = useState({
    institution_code: '', full_name: '', email: '', password: '', requested_role: 'Student',
    department_id: '', class_id: '', registration_number: '', programme: '', semester: '1',
    parent_student_registration_number: '', relationship_label: 'Parent',
  })
  const [options, setOptions] = useState<Options>(emptyOptions)
  const [optionsLoading, setOptionsLoading] = useState(false)
  const [optionsError, setOptionsError] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const departmentRequired = ['Student', 'HOD', 'Faculty'].includes(form.requested_role)
  const filteredProgrammes = useMemo(() => options.programmes.filter(item => item.department_id === form.department_id), [options.programmes, form.department_id])
  const filteredClasses = useMemo(() => options.classes.filter(item =>
    (form.requested_role === 'Class Advisor' || item.department_id === form.department_id) &&
    (form.requested_role !== 'Student' || item.semester === Number(form.semester))
  ), [options.classes, form.department_id, form.requested_role, form.semester])

  useEffect(() => {
    if (process.env.NEXT_PUBLIC_INSTITUTIONAL_API_ENABLED !== 'true') return
    const code = form.institution_code.trim().toUpperCase()
    if (code.length < 2) { setOptions(emptyOptions); setOptionsError(''); setOptionsLoading(false); return }
    let cancelled = false
    setOptionsLoading(true)
    setOptionsError('')
    const handle = window.setTimeout(() => {
      api.getRegistrationOptions(code).then((result: Options) => {
        if (!cancelled) setOptions({ departments: result.departments || [], programmes: result.programmes || [], classes: result.classes || [] })
      }).catch((err: any) => {
        if (!cancelled) { setOptions(emptyOptions); setOptionsError(err?.response?.data?.detail || 'Check the institution code to load its departments and classes.') }
      }).finally(() => { if (!cancelled) setOptionsLoading(false) })
    }, 350)
    return () => { cancelled = true; window.clearTimeout(handle) }
  }, [form.institution_code])

  const update = (key: string, value: string) => setForm(previous => ({
    ...previous,
    [key]: value,
    ...(key === 'department_id' ? { class_id: '', programme: '' } : {}),
    ...(key === 'semester' ? { class_id: '' } : {}),
    ...(key === 'requested_role' ? { department_id: '', class_id: '', programme: '' } : {}),
  }))

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    setSuccess('')
    setSubmitting(true)
    try {
      const payload = {
        institution_code: form.institution_code.trim().toUpperCase(),
        full_name: form.full_name.trim(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
        requested_role: form.requested_role,
        ...(form.department_id ? { department_id: form.department_id } : {}),
        ...(form.class_id ? { class_id: form.class_id } : {}),
        ...(form.requested_role === 'Student' ? {
          registration_number: form.registration_number.trim(),
          programme: form.programme || undefined,
          semester: Number(form.semester),
        } : {}),
        ...(form.requested_role === 'Parent' ? {
          parent_student_registration_number: form.parent_student_registration_number.trim(),
          relationship_label: form.relationship_label.trim(),
        } : {}),
      }
      const result = await api.registerInstitutionalAccount(payload)
      setSuccess(result.message || 'Registration submitted for approval.')
      window.setTimeout(() => router.replace('/auth/sign-in'), 2600)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Unable to submit registration. Check the details and try again.')
    } finally { setSubmitting(false) }
  }

  if (process.env.NEXT_PUBLIC_INSTITUTIONAL_API_ENABLED !== 'true') {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#f7f8fc] px-4 py-8 text-slate-900">
        <Card className="w-full max-w-lg border-slate-200 bg-white text-slate-900"><CardContent className="p-7">
          <h1 className="text-xl font-bold">Institutional server not connected</h1>
          <p className="mt-3 text-sm leading-6 text-slate-500">Institutional registration is temporarily unavailable. Please try again shortly.</p>
          <Link href="/" className="mt-5 inline-block text-sm font-semibold text-indigo-700">Back to EDU_ONE</Link>
        </CardContent></Card>
      </main>
    )
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f7f8fc] px-4 py-8 text-slate-900">
      <Card className="w-full max-w-xl border-slate-200 bg-white text-slate-900"><CardContent className="p-6 sm:p-8">
        <Link href="/" className="mb-6 inline-flex items-center gap-2 text-sm text-slate-500 hover:text-indigo-700"><ArrowLeft className="h-4 w-4" /> Back to EDU_ONE</Link>
        <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-700"><Building2 className="h-6 w-6" /></div>
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-indigo-700">New institutional account</p>
        <h1 className="mt-2 text-2xl font-bold">Create your account</h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">Choose the position you are requesting. Your institution administrator must approve your request before you can sign in.</p>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <label className="block"><span className="mb-2 block text-sm font-medium">Institution code</span><div className="relative"><Building2 className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required minLength={2} maxLength={40} value={form.institution_code} onChange={e => update('institution_code', e.target.value)} placeholder="Institution code" className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /></div>{optionsLoading && <span className="mt-1 block text-xs text-slate-500">Loading institution options…</span>}{optionsError && <span role="status" className="mt-1 block text-xs text-amber-300">{optionsError}</span>}</label>
          <label className="block"><span className="mb-2 block text-sm font-medium">Full name</span><div className="relative"><UserRound className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required minLength={2} maxLength={160} autoComplete="name" value={form.full_name} onChange={e => update('full_name', e.target.value)} placeholder="Your full name" className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /></div></label>
          <label className="block"><span className="mb-2 block text-sm font-medium">Email address</span><div className="relative"><Mail className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required type="email" maxLength={254} autoComplete="email" value={form.email} onChange={e => update('email', e.target.value)} placeholder="name@example.com" className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /></div></label>
          <label className="block"><span className="mb-2 block text-sm font-medium">Position requested</span><select value={form.requested_role} onChange={e => update('requested_role', e.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600">{positions.map(position => <option key={position} value={position}>{position}</option>)}</select></label>
          {departmentRequired && <label className="block"><span className="mb-2 block text-sm font-medium">Department</span><select required value={form.department_id} onChange={e => update('department_id', e.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600"><option value="">Select department</option>{options.departments.map(item => <option key={item.id} value={item.id}>{item.name} ({item.code})</option>)}</select></label>}
          {form.requested_role === 'Student' && <>
            <label className="block"><span className="mb-2 block text-sm font-medium">Student registration number</span><input required maxLength={60} value={form.registration_number} onChange={e => update('registration_number', e.target.value)} placeholder="College-issued registration number" className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600" /></label>
            <label className="block"><span className="mb-2 block text-sm font-medium">Programme (optional)</span><select value={form.programme} onChange={e => update('programme', e.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600"><option value="">Select programme</option>{filteredProgrammes.map(item => <option key={item.id} value={item.name}>{item.name}</option>)}</select></label>
            <label className="block"><span className="mb-2 block text-sm font-medium">Semester</span><select required value={form.semester} onChange={e => update('semester', e.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600">{Array.from({ length: 12 }, (_, i) => i + 1).map(n => <option key={n} value={n}>{n}</option>)}</select></label>
            <label className="block"><span className="mb-2 block text-sm font-medium">Class / section (optional)</span><select value={form.class_id} onChange={e => update('class_id', e.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600"><option value="">Not assigned yet</option>{filteredClasses.map(item => <option key={item.id} value={item.id}>{item.name} · {item.code}</option>)}</select></label>
          </>}
          {form.requested_role === 'Class Advisor' && <label className="block"><span className="mb-2 block text-sm font-medium">Class / section</span><select required value={form.class_id} onChange={e => update('class_id', e.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600"><option value="">Select class</option>{filteredClasses.map(item => <option key={item.id} value={item.id}>{item.name} · {item.code} (Semester {item.semester})</option>)}</select></label>}
          {form.requested_role === 'Parent' && <>
            <label className="block"><span className="mb-2 block text-sm font-medium">Student registration number</span><input required maxLength={60} value={form.parent_student_registration_number} onChange={e => update('parent_student_registration_number', e.target.value)} placeholder="Student's college registration number" className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600" /></label>
            <label className="block"><span className="mb-2 block text-sm font-medium">Relationship</span><select value={form.relationship_label} onChange={e => update('relationship_label', e.target.value)} className="h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm outline-none focus:border-indigo-600"><option>Parent</option><option>Mother</option><option>Father</option><option>Guardian</option></select></label>
            <p className="text-xs text-amber-300">Parent access to a student’s records remains restricted until the institution verifies the relationship.</p>
          </>}
          <label className="block"><span className="mb-2 block text-sm font-medium">Password</span><div className="relative"><LockKeyhole className="absolute left-3 top-3.5 h-4 w-4 text-slate-500" /><input required type="password" minLength={8} maxLength={1024} pattern="(?=.*[A-Z])(?=.*[a-z])(?=.*[0-9])(?=.*[^A-Za-z0-9\\s]).{8,}" title="At least 8 characters, including uppercase, lowercase, a number and a special character." autoComplete="new-password" value={form.password} onChange={e => update('password', e.target.value)} placeholder="8+ characters: uppercase, lowercase, number, special" className="h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm outline-none focus:border-indigo-600" /><p className="ml-10 mt-1 text-xs text-slate-500">Use at least 8 characters with 1 uppercase, 1 lowercase, 1 number and 1 special character.</p></div></label>
          {error && <p role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-2 text-sm text-red-200">{error}</p>}
          {success && <p role="status" className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200">{success}</p>}
          <Button type="submit" disabled={submitting || !!success || optionsLoading || (departmentRequired && !form.department_id) || (form.requested_role === 'Class Advisor' && !form.class_id)} className="w-full bg-[#263b80] text-white hover:bg-[#1d2f69]">{submitting ? 'Submitting…' : 'Submit for approval'}</Button>
        </form>
        <p className="mt-5 text-center text-sm text-slate-500">Already registered? <Link href="/auth/sign-in" className="font-semibold text-indigo-700">Sign in</Link></p>
      </CardContent></Card>
    </main>
  )
}
