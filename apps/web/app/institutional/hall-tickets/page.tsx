'use client'

import { FormEvent, useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, CheckCircle2, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'
import { useAuthStore } from '@/lib/auth-store'

type Ticket = {
  id: string
  ticket_number: string
  status: 'issued' | 'held' | 'revoked'
  registration_number?: string
  student_name?: string
  exam_title?: string
  exam_code?: string
  exam_start?: string
  eligibility_details: { reasons?: string[]; attendance_percent?: number | null; attendance_threshold_percent?: number | null; outstanding_fee_amount?: number }
  seat?: { room: string; seat_number: string } | null
}

export default function HallTicketsPage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading } = useAuthStore()
  const role = user?.role || ''
  const studentMode = role === 'Student'
  const parentMode = role === 'Parent'
  const canManagePolicy = role === 'College Admin'
  const canManageTickets = ['College Admin', 'Exam Cell'].includes(role)
  const [policyConfigured, setPolicyConfigured] = useState(false)
  const [attendanceThreshold, setAttendanceThreshold] = useState('')
  const [requireFees, setRequireFees] = useState(false)
  const [excusedCounts, setExcusedCounts] = useState(true)
  const [exams, setExams] = useState<any[]>([])
  const [selectedExamId, setSelectedExamId] = useState('')
  const [tickets, setTickets] = useState<Ticket[]>([])
  const [studentTickets, setStudentTickets] = useState<Ticket[]>([])
  const [linkedStudents, setLinkedStudents] = useState<any[]>([])
  const [selectedStudentId, setSelectedStudentId] = useState('')
  const [seatDrafts, setSeatDrafts] = useState<Record<string, { room: string; seat_number: string }>>({})
  const [summary, setSummary] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadExamTickets = useCallback(async (examId: string) => {
    const rows = await api.getExamHallTickets(examId)
    setTickets(rows)
    const drafts: Record<string, { room: string; seat_number: string }> = {}
    rows.forEach((ticket: Ticket) => { if (ticket.seat) drafts[ticket.id] = { room: ticket.seat.room, seat_number: ticket.seat.seat_number } })
    setSeatDrafts(drafts)
  }, [])

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      if (studentMode) {
        setStudentTickets(await api.getMyHallTickets())
      } else if (parentMode) {
        const linked = await api.getMyLinkedStudents()
        setLinkedStudents(linked)
        const selected = linked.find((item: any) => item.student_profile_id === selectedStudentId) || linked[0]
        setSelectedStudentId(selected?.student_profile_id || '')
        setStudentTickets(selected ? await api.getLinkedStudentHallTickets(selected.student_profile_id) : [])
      } else if (canManageTickets || canManagePolicy) {
        const result = await api.getExamEligibilityPolicy()
        setPolicyConfigured(Boolean(result.configured))
        if (canManagePolicy) {
          setAttendanceThreshold(result.policy?.attendance_threshold_percent == null ? '' : String(result.policy.attendance_threshold_percent))
          setRequireFees(Boolean(result.policy?.require_fee_clearance))
          setExcusedCounts(result.policy?.excused_counts_as_present ?? true)
        }
        if (canManageTickets) {
          const rows = (await api.getInstitutionalExams()).filter((item: any) => item.status === 'published')
          setExams(rows)
          const selected = rows.find((item: any) => item.id === selectedExamId) || rows[0]
          setSelectedExamId(selected?.id || '')
          if (selected) await loadExamTickets(selected.id)
        }
      } else {
        setError('This account does not have hall-ticket access.')
      }
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to load hall-ticket information.')
    } finally { setLoading(false) }
  }, [studentMode, parentMode, canManageTickets, canManagePolicy, selectedExamId, selectedStudentId, loadExamTickets])

  useEffect(() => {
    if (isLoading) return
    if (!isAuthenticated || !user || !token || token === 'demo-session') { router.replace('/'); return }
    void load()
  }, [isAuthenticated, isLoading, load, router, token, user])

  const savePolicy = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError(''); setSuccess('')
    try {
      await api.saveExamEligibilityPolicy({
        attendance_threshold_percent: attendanceThreshold.trim() ? Number(attendanceThreshold) : null,
        require_fee_clearance: requireFees,
        excused_counts_as_present: excusedCounts,
      })
      setPolicyConfigured(true); setSuccess('Exam eligibility policy saved.')
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Check the attendance threshold and try again.')
    } finally { setSaving(false) }
  }

  const issue = async () => {
    if (!selectedExamId) return
    setSaving(true); setError(''); setSuccess(''); setSummary(null)
    try {
      const result = await api.issueHallTickets(selectedExamId)
      setSummary(result); setSuccess('Hall-ticket eligibility processed.')
      await loadExamTickets(selectedExamId)
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to issue hall tickets.')
    } finally { setSaving(false) }
  }

  const allocate = async () => {
    if (!selectedExamId) return
    const allocations = tickets.filter(ticket => ticket.status === 'issued').map(ticket => ({
      hall_ticket_id: ticket.id,
      room: seatDrafts[ticket.id]?.room || '',
      seat_number: seatDrafts[ticket.id]?.seat_number || '',
    })).filter(item => item.room.trim() && item.seat_number.trim())
    if (!allocations.length) { setError('Enter a room and seat number for at least one issued ticket.'); return }
    setSaving(true); setError(''); setSuccess('')
    try {
      const result = await api.allocateExamSeats(selectedExamId, allocations)
      setSuccess(result.allocated + ' seat allocations saved.')
      await loadExamTickets(selectedExamId)
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to save seating. Check for duplicate seats.')
    } finally { setSaving(false) }
  }

  const changeParentStudent = async (id: string) => {
    setSelectedStudentId(id); setError('')
    try { setStudentTickets(await api.getLinkedStudentHallTickets(id)) }
    catch (err: any) { setError(err?.response?.data?.detail || 'Unable to load linked student tickets.') }
  }

  if (isLoading || loading) return <main className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">Loading hall tickets...</main>

  return (
    <main className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-5 py-4">
          <Link href="/institutional" className="inline-flex items-center gap-2 text-sm text-indigo-600"><ArrowLeft className="h-4 w-4" /> Workspace</Link>
          <h1 className="mt-2 text-xl font-bold text-slate-950">Hall tickets and exam seating</h1>
          <p className="text-sm text-slate-500">Eligibility checks, ticket issue status and seat allocation</p>
        </div>
      </header>
      <div className="mx-auto max-w-6xl space-y-5 px-5 py-8">
        {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        {success && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{success}</p>}
        {canManagePolicy && <Card><CardContent className="p-5">
          <h2 className="font-semibold">Institution exam eligibility policy</h2>
          <p className="mt-2 text-sm text-slate-600">Set only the rules approved by your institution. If no attendance threshold is entered, attendance is not used as a hold. Fee clearance is checked against invoices due on or before the exam date; only verified payments reduce the balance.</p>
          <form onSubmit={savePolicy} className="mt-4 grid gap-4 md:grid-cols-3">
            <label className="block text-sm">Attendance threshold (%)<input type="number" min="0" max="100" step="0.01" value={attendanceThreshold} onChange={e => setAttendanceThreshold(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="Leave blank to disable" /></label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={requireFees} onChange={e => setRequireFees(e.target.checked)} /> Require fee clearance</label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={excusedCounts} onChange={e => setExcusedCounts(e.target.checked)} /> Count excused attendance as present</label>
            <div className="md:col-span-3"><Button type="submit" disabled={saving}>{saving ? 'Saving...' : policyConfigured ? 'Update eligibility policy' : 'Save eligibility policy'}</Button></div>
          </form>
        </CardContent></Card>}
        {canManageTickets && <Card><CardContent className="p-5">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <label className="block min-w-64 flex-1 text-sm font-medium">Published exam<select value={selectedExamId} onChange={async e => { setSelectedExamId(e.target.value); if (e.target.value) { try { await loadExamTickets(e.target.value) } catch { setError('Unable to load exam tickets.') } } }} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3"><option value="">Select exam</option>{exams.map(exam => <option key={exam.id} value={exam.id}>{exam.code} · {exam.title}</option>)}</select></label>
            <Button onClick={() => void issue()} disabled={saving || !selectedExamId}><RefreshCw className="mr-2 h-4 w-4" /> Issue / recheck tickets</Button>
          </div>
          {!policyConfigured && <p className="mt-3 text-sm text-amber-700">Save the eligibility policy before issuing tickets.</p>}
          {summary && <div className="mt-4 grid grid-cols-3 gap-3"><div className="rounded-lg bg-slate-50 p-3"><p className="text-xs text-slate-500">Processed</p><p className="text-xl font-semibold">{summary.total}</p></div><div className="rounded-lg bg-emerald-50 p-3"><p className="text-xs text-emerald-700">Issued</p><p className="text-xl font-semibold text-emerald-800">{summary.issued}</p></div><div className="rounded-lg bg-amber-50 p-3"><p className="text-xs text-amber-700">On hold</p><p className="text-xl font-semibold text-amber-800">{summary.held}</p></div></div>}
        </CardContent></Card>}
        {canManageTickets && selectedExamId && <Card><CardContent className="p-5">
          <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold">Hall-ticket register</h2><Button variant="outline" onClick={() => void allocate()} disabled={saving || !tickets.some(t => t.status === 'issued')}><CheckCircle2 className="mr-2 h-4 w-4" /> Save seating</Button></div>
          <div className="mt-4 space-y-3">
            {tickets.map(ticket => <div key={ticket.id} className="grid gap-3 rounded-xl border border-slate-200 p-3 md:grid-cols-[1fr_auto_1fr] md:items-center">
              <div><p className="font-medium">{ticket.student_name}</p><p className="text-xs text-slate-500">{ticket.registration_number} · {ticket.ticket_number}</p>{ticket.eligibility_details?.reasons?.length ? <p className="mt-1 text-xs text-amber-700">{ticket.eligibility_details.reasons.map(reason => reason.replaceAll('_', ' ')).join(' · ')}</p> : null}</div>
              <span className={ticket.status === 'issued' ? 'rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700' : 'rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800'}>{ticket.status}</span>
              {ticket.status === 'issued' ? <div className="grid grid-cols-2 gap-2"><input aria-label="Room" value={seatDrafts[ticket.id]?.room || ''} onChange={e => setSeatDrafts(current => ({ ...current, [ticket.id]: { room: e.target.value, seat_number: current[ticket.id]?.seat_number || '' } }))} className="h-10 rounded-lg border border-slate-300 px-2 text-sm" placeholder="Room" /><input aria-label="Seat number" value={seatDrafts[ticket.id]?.seat_number || ''} onChange={e => setSeatDrafts(current => ({ ...current, [ticket.id]: { room: current[ticket.id]?.room || '', seat_number: e.target.value } }))} className="h-10 rounded-lg border border-slate-300 px-2 text-sm" placeholder="Seat" /></div> : <p className="text-xs text-slate-500">Resolve eligibility holds before seating.</p>}
            </div>)}
            {!tickets.length && <p className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">No tickets issued for this exam yet.</p>}
          </div>
        </CardContent></Card>}
        {(studentMode || parentMode) && <Card><CardContent className="p-5">
<p className="mb-4 text-sm text-slate-600">{parentMode && !linkedStudents.length ? "No institution-verified student link is available for this parent account." : ""}</p>
                    {parentMode && <label className="mb-4 block text-sm font-medium">Linked student<select value={selectedStudentId} onChange={e => void changeParentStudent(e.target.value)} className="mt-1 h-10 w-full max-w-xl rounded-lg border border-slate-300 bg-white px-3"><option value="">Select student</option>{linkedStudents.map(item => <option key={item.student_profile_id} value={item.student_profile_id}>{item.student_name} · {item.registration_number}</option>)}</select></label>}
          <h2 className="font-semibold">Your hall tickets</h2>
          <div className="mt-4 space-y-3">{studentTickets.map(ticket => <div key={ticket.id} className="rounded-xl border border-slate-200 p-4"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="font-semibold">{ticket.exam_title}</p><p className="text-xs text-slate-500">{ticket.exam_code} · {ticket.exam_start ? new Date(ticket.exam_start).toLocaleString() : ''}</p><p className="mt-2 text-sm">{ticket.ticket_number}</p></div><span className={ticket.status === 'issued' ? 'rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700' : 'rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800'}>{ticket.status}</span></div>{ticket.status === 'issued' && ticket.seat && <p className="mt-3 rounded-lg bg-slate-50 p-3 text-sm">Room: <strong>{ticket.seat.room}</strong> · Seat: <strong>{ticket.seat.seat_number}</strong></p>}{ticket.eligibility_details?.reasons?.length ? <p className="mt-2 text-sm text-amber-700">On hold: {ticket.eligibility_details.reasons.map(reason => reason.replaceAll('_', ' ')).join(', ')}</p> : null}</div>)}{!studentTickets.length && <p className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">No hall tickets are available yet.</p>}</div>
        </CardContent></Card>}
      </div>
    </main>
  )
}
