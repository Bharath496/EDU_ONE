'use client'

import { FormEvent, useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Users } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'
import { useAuthStore } from '@/lib/auth-store'

export default function HrStaffPage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading } = useAuthStore()
  const [departments, setDepartments] = useState<any[]>([])
  const [candidates, setCandidates] = useState<any[]>([])
  const [staff, setStaff] = useState<any[]>([])
  const [userId, setUserId] = useState('')
  const [employeeCode, setEmployeeCode] = useState('')
  const [departmentId, setDepartmentId] = useState('')
  const [designation, setDesignation] = useState('')
  const [employmentType, setEmploymentType] = useState('full_time')
  const [joiningDate, setJoiningDate] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const canManage = ['HR', 'College Admin'].includes(user?.role || '')

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const [departmentRows, candidateRows, staffRows] = await Promise.all([
        api.getHrDepartments(), api.getHrStaffCandidates(), api.getHrStaff(),
      ])
      setDepartments(departmentRows || [])
      setCandidates(candidateRows || [])
      setStaff(staffRows || [])
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to load HR records.')
    } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    if (isLoading) return
    if (!isAuthenticated || !user || !token || token === 'demo-session' || !canManage) { router.replace('/institutional'); return }
    void load()
  }, [canManage, isAuthenticated, isLoading, load, router, token, user])

  const createProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError(''); setSuccess('')
    try {
      await api.createHrStaffProfile({
        user_id: userId, employee_code: employeeCode, department_id: departmentId || null,
        designation, employment_type: employmentType, joining_date: joiningDate,
      })
      setUserId(''); setEmployeeCode(''); setDepartmentId(''); setDesignation(''); setEmploymentType('full_time'); setJoiningDate('')
      setSuccess('Staff profile created.')
      await load()
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to create staff profile. Check employee code and account selection.')
    } finally { setSaving(false) }
  }

  const updateStatus = async (profileId: string, status: string) => {
    setSaving(true); setError(''); setSuccess('')
    try {
      await api.updateHrStaffProfile(profileId, { status })
      setSuccess('Staff status updated.')
      await load()
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to update staff status.')
    } finally { setSaving(false) }
  }

  if (isLoading || loading) return <main className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">Loading HR records...</main>

  return (
    <main className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white"><div className="mx-auto max-w-6xl px-5 py-4"><Link href="/institutional" className="inline-flex items-center gap-2 text-sm text-indigo-600"><ArrowLeft className="h-4 w-4" /> Workspace</Link><h1 className="mt-2 text-xl font-bold text-slate-950">HR and staff directory</h1><p className="text-sm text-slate-500">Institution-scoped employee profiles and department assignments</p></div></header>
      <div className="mx-auto max-w-6xl space-y-5 px-5 py-8">
        {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        {success && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{success}</p>}
        <Card><CardContent className="p-5">
          <h2 className="flex items-center gap-2 font-semibold"><Users className="h-4 w-4" /> Create staff profile</h2>
          <p className="mt-2 text-sm text-slate-600">The user account must already exist in this institution and have an eligible staff role. This form creates the HR profile; it does not create login credentials.</p>
          <form onSubmit={createProfile} className="mt-4 grid gap-3 sm:grid-cols-2">
            <label className="text-sm">Staff account<select required value={userId} onChange={e => setUserId(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3"><option value="">Choose staff account</option>{candidates.map(item => <option key={item.user_id} value={item.user_id}>{item.full_name} · {item.email} · {item.roles.join(', ')}</option>)}</select></label>
            <label className="text-sm">Employee code<input required value={employeeCode} onChange={e => setEmployeeCode(e.target.value)} maxLength={40} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="EMP001" /></label>
            <label className="text-sm">Department<select value={departmentId} onChange={e => setDepartmentId(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3"><option value="">No department</option>{departments.map(item => <option key={item.id} value={item.id}>{item.code} · {item.name}</option>)}</select></label>
            <label className="text-sm">Designation<input required value={designation} onChange={e => setDesignation(e.target.value)} maxLength={100} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="Assistant Professor" /></label>
            <label className="text-sm">Employment type<select value={employmentType} onChange={e => setEmploymentType(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3"><option value="full_time">Full-time</option><option value="part_time">Part-time</option><option value="contract">Contract</option><option value="intern">Intern</option><option value="temporary">Temporary</option></select></label>
            <label className="text-sm">Joining date<input required type="date" value={joiningDate} onChange={e => setJoiningDate(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" /></label>
            <div className="sm:col-span-2"><Button type="submit" disabled={saving || !userId || !employeeCode.trim() || !designation.trim() || !joiningDate}>{saving ? 'Saving...' : 'Create staff profile'}</Button></div>
          </form>
        </CardContent></Card>
        <Card><CardContent className="p-5">
          <div className="flex items-center justify-between gap-3"><h2 className="font-semibold">Staff directory ({staff.length})</h2><Button size="sm" variant="outline" onClick={() => void load()} disabled={saving}>Refresh</Button></div>
          <div className="mt-4 space-y-3">{staff.map(item => <div key={item.id} className="grid gap-3 rounded-xl border border-slate-200 p-3 md:grid-cols-[1fr_1fr_auto] md:items-center"><div><p className="font-medium">{item.full_name} · {item.employee_code}</p><p className="text-xs text-slate-500">{item.email} · {item.designation}</p><p className="text-xs text-slate-500">{item.department_name || 'No department'} · {item.employment_type.replaceAll('_', ' ')} · Joined {item.joining_date}</p></div><p className="text-sm text-slate-600">{item.status}</p><select aria-label={'Status for ' + item.full_name} value={item.status} onChange={e => void updateStatus(item.id, e.target.value)} disabled={saving} className="h-10 rounded-lg border border-slate-300 bg-white px-3 text-sm"><option value="active">Active</option><option value="on_leave">On leave</option><option value="inactive">Inactive</option></select></div>)}
            {!staff.length && <p className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">No staff profiles have been created yet.</p>}
          </div>
        </CardContent></Card>
      </div>
    </main>
  )
}
