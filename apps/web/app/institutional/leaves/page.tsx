'use client'

import { FormEvent, useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, CalendarDays, Check, X } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'
import { useAuthStore } from '@/lib/auth-store'

type LeaveRow = {
  id: string
  leave_type: string
  start_date: string
  end_date: string
  reason: string
  status: 'pending' | 'approved' | 'rejected' | 'cancelled'
  review_note?: string | null
}
type LinkedStudent = {
  student_profile_id: string
  registration_number: string
  student_name: string
  programme?: string | null
  semester?: number | null
}

export default function InstitutionalLeavesPage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading } = useAuthStore()
  const [rows, setRows] = useState<LeaveRow[]>([])
  const [linkedStudents, setLinkedStudents] = useState<LinkedStudent[]>([])
  const [studentProfileId, setStudentProfileId] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [leaveType, setLeaveType] = useState<'casual' | 'sick' | 'earned' | 'on_duty' | 'other'>('casual')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [reason, setReason] = useState('')
  const reviewer = ['College Admin', 'HR', 'Principal', 'Vice Principal', 'HOD', 'Class Advisor'].includes(user?.role || '')
  const canCreate = user?.role !== 'Parent' || linkedStudents.length > 0

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const requests = await api.getLeaveRequests()
      setRows(requests)
      if (user?.role === 'Parent') {
        const linked = await api.getMyLinkedStudents()
        setLinkedStudents(linked)
        if (!studentProfileId && linked.length) setStudentProfileId(linked[0].student_profile_id)
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Unable to load leave requests.')
    } finally {
      setLoading(false)
    }
  }, [studentProfileId, user?.role])

  useEffect(() => {
    if (isLoading) return
    if (!isAuthenticated || !user || !token || token === 'demo-session') { router.replace('/'); return }
    void load()
  }, [isAuthenticated, isLoading, load, router, token, user])

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSaving(true); setError(''); setSuccess('')
    try {
      await api.createLeaveRequest({
        leave_type: leaveType, start_date: startDate, end_date: endDate, reason,
        ...(user?.role === 'Parent' ? { student_profile_id: studentProfileId } : {}),
      })
      setReason(''); setSuccess('Leave request submitted for review.')
      await load()
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to submit leave request.') }
    finally { setSaving(false) }
  }

  const decide = async (id: string, status: 'approved' | 'rejected') => {
    setError(''); setSuccess('')
    try {
      await api.decideLeaveRequest(id, status)
      setSuccess('Leave request ' + status + '.')
      await load()
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to update leave request.') }
  }

  if (isLoading || loading) return <main className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">Loading leave requests...</main>

  return (
    <main className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <div><Link href="/institutional" className="inline-flex items-center gap-2 text-sm text-indigo-600"><ArrowLeft className="h-4 w-4" /> Workspace</Link><h1 className="mt-2 text-xl font-bold text-slate-950">Leave management</h1><p className="text-sm text-slate-500">{user?.collegeName}</p></div>
          <div className="flex items-center gap-2 text-sm text-slate-600"><CalendarDays className="h-4 w-4" /> {rows.length} requests</div>
        </div>
      </header>
      <div className="mx-auto grid max-w-7xl gap-6 px-5 py-8 lg:grid-cols-[360px_1fr]">
        {canCreate && <Card><CardContent className="p-5">
          <h2 className="font-semibold text-slate-950">Request leave</h2>
          <form onSubmit={submit} className="mt-4 space-y-3">
            {user?.role === 'Parent' && <label className="block text-sm">Student<select required value={studentProfileId} onChange={e => setStudentProfileId(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3">{linkedStudents.map(student => <option key={student.student_profile_id} value={student.student_profile_id}>{student.student_name} · {student.registration_number}</option>)}</select></label>}
            <label className="block text-sm">Leave type<select value={leaveType} onChange={e => setLeaveType(e.target.value as typeof leaveType)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3"><option value="casual">Casual</option><option value="sick">Sick</option><option value="earned">Earned</option><option value="on_duty">On duty</option><option value="other">Other</option></select></label>
            <label className="block text-sm">From<input required type="date" value={startDate} onChange={e => setStartDate(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" /></label>
            <label className="block text-sm">To<input required type="date" min={startDate || undefined} value={endDate} onChange={e => setEndDate(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" /></label>
            <label className="block text-sm">Reason<textarea required minLength={5} maxLength={4000} value={reason} onChange={e => setReason(e.target.value)} rows={4} className="mt-1 w-full rounded-lg border border-slate-300 p-3" /></label>
            {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
            {success && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{success}</p>}
            <Button type="submit" disabled={saving || !startDate || !endDate || endDate < startDate || (user?.role === 'Parent' && !studentProfileId)} className="w-full">{saving ? 'Submitting...' : 'Submit request'}</Button>
          </form>
        </CardContent></Card>}
        <Card><CardContent className="p-5">
          <h2 className="font-semibold text-slate-950">{reviewer ? 'Institution leave requests' : user?.role === 'Parent' ? 'Linked student leave requests' : 'My leave requests'}</h2>
          {error && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          {success && <p role="status" className="mt-3 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{success}</p>}
          <div className="mt-4 space-y-3">
            {rows.map(row => <div key={row.id} className="rounded-xl border border-slate-200 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-medium text-slate-900 capitalize">{row.leave_type.replace('_', ' ')} leave</p><p className="mt-1 text-sm text-slate-600">{row.start_date} to {row.end_date}</p></div><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">{row.status}</span></div>
              <p className="mt-3 whitespace-pre-wrap text-sm text-slate-700">{row.reason}</p>
              {row.review_note && <p className="mt-2 text-sm text-slate-500">Review note: {row.review_note}</p>}
              {reviewer && row.status === 'pending' && <div className="mt-3 flex gap-2"><Button size="sm" onClick={() => void decide(row.id, 'approved')} className="gap-1"><Check className="h-4 w-4" /> Approve</Button><Button size="sm" variant="outline" onClick={() => void decide(row.id, 'rejected')} className="gap-1"><X className="h-4 w-4" /> Reject</Button></div>}
            </div>)}
            {rows.length === 0 && <p className="py-8 text-center text-sm text-slate-500">No leave requests found.</p>}
          </div>
        </CardContent></Card>
      </div>
    </main>
  )
}
