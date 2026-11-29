'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Check, RefreshCw, ShieldCheck, X } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'
import { useAuthStore } from '@/lib/auth-store'

type Registration = {
  id: string; name: string; email: string; requested_role: string; created_at: string
  department_id?: string | null; department_name?: string | null; class_id?: string | null; class_name?: string | null
  registration_number?: string | null; programme?: string | null; semester?: number | null
  parent_student_registration_number?: string | null; relationship_label?: string
}
type ParentLink = {
  id: string; parent_name: string; parent_email: string; student_name: string
  student_registration_number: string; relationship: string; is_verified: boolean
}

export default function RegistrationApprovalsPage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading } = useAuthStore()
  const [rows, setRows] = useState<Registration[]>([])
  const [parentLinks, setParentLinks] = useState<ParentLink[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const [requests, links] = await Promise.all([
        api.getRegistrationRequests('pending'),
        api.getInstitutionalParentLinks(false),
      ])
      setRows(Array.isArray(requests.items) ? requests.items : [])
      setParentLinks(Array.isArray(links) ? links : [])
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to load registration requests and parent links.') }
    finally { setLoading(false) }
  }, [])
  useEffect(() => {
    if (isLoading) return
    if (!isAuthenticated || !token || !user || user.role !== 'College Admin') { router.replace('/institutional'); return }
    void load()
  }, [isAuthenticated, isLoading, load, router, token, user])
  const decide = async (row: Registration, decision: 'approved' | 'rejected') => {
    setBusy(row.id); setError(''); setNotice('')
    try {
      await api.decideRegistration(row.id, decision)
      setNotice(row.name + (decision === 'approved' ? ' approved. Their account can now sign in.' : "'s request was rejected."))
      await load()
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to process this request.') }
    finally { setBusy(null) }
  }
  const verifyParent = async (link: ParentLink) => {
    setBusy(link.id); setError(''); setNotice('')
    try {
      await api.verifyInstitutionalParentLink(link.id)
      setNotice(`Verified ${link.relationship.toLowerCase()} access for ${link.parent_name} to ${link.student_name}.`)
      await load()
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to verify this parent/student relationship.') }
    finally { setBusy(null) }
  }
  return (
    <main className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white"><div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4"><div><Link href="/institutional" className="inline-flex items-center gap-2 text-sm text-slate-500"><ArrowLeft className="h-4 w-4" /> Workspace</Link><h1 className="mt-2 text-xl font-bold text-slate-950">Registration approvals</h1><p className="text-sm text-slate-500">Review position requests and verify parent relationships.</p></div><Button variant="outline" onClick={() => void load()} disabled={loading}><RefreshCw className="mr-2 h-4 w-4" />Refresh</Button></div></header>
      <div className="mx-auto max-w-5xl space-y-5 px-4 py-6">
        {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        {notice && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}
        <Card><CardContent className="flex items-center justify-between p-5"><div><p className="text-sm text-slate-500">Pending registration requests</p><p className="text-3xl font-bold text-slate-950">{rows.length}</p></div><ShieldCheck className="h-8 w-8 text-indigo-600" /></CardContent></Card>
        <section className="space-y-3"><h2 className="font-semibold text-slate-900">Account requests</h2>
          {loading ? <p className="py-8 text-center text-sm text-slate-500">Loading requests...</p> : rows.length === 0 ? <Card><CardContent className="p-8 text-center"><p className="font-semibold text-slate-900">No pending registrations</p><p className="mt-1 text-sm text-slate-500">New requests will appear here.</p></CardContent></Card> : rows.map(row => <Card key={row.id}><CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"><div className="min-w-0"><p className="font-semibold text-slate-950">{row.name}</p><p className="mt-1 break-all text-sm text-slate-500">{row.email}</p><div className="mt-2 flex flex-wrap gap-2 text-xs"><span className="rounded-full bg-indigo-50 px-3 py-1 font-semibold text-indigo-700">{row.requested_role}</span><span className="rounded-full bg-slate-100 px-3 py-1 text-slate-600">Requested {new Date(row.created_at).toLocaleString()}</span></div><p className="mt-2 text-xs text-slate-600">{row.registration_number && `Registration no.: ${row.registration_number} · `}{row.programme && `${row.programme} · `}{row.semester && `Semester ${row.semester} · `}{row.department_name && `Department: ${row.department_name} · `}{row.class_name && `Class: ${row.class_name} · `}{row.parent_student_registration_number && `Linked student: ${row.parent_student_registration_number} · `}{row.relationship_label && row.requested_role === 'Parent' ? `Relationship: ${row.relationship_label}` : ''}</p></div><div className="flex shrink-0 gap-2"><Button onClick={() => void decide(row, 'approved')} disabled={busy === row.id} className="gap-2"><Check className="h-4 w-4" />Approve</Button><Button variant="outline" onClick={() => void decide(row, 'rejected')} disabled={busy === row.id} className="gap-2 text-red-700"><X className="h-4 w-4" />Reject</Button></div></CardContent></Card>)}
        </section>
        <section className="space-y-3"><div><h2 className="font-semibold text-slate-900">Parent relationship verification</h2><p className="text-sm text-slate-500">Parent accounts can sign in after approval, but cannot view student records until this relationship is verified.</p></div>
          {loading ? <p className="py-4 text-sm text-slate-500">Loading parent links...</p> : parentLinks.length === 0 ? <Card><CardContent className="p-6 text-sm text-slate-500">No parent relationships are waiting for verification.</CardContent></Card> : parentLinks.map(link => <Card key={link.id}><CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-semibold text-slate-900">{link.parent_name} <span className="font-normal text-slate-500">({link.relationship})</span></p><p className="text-sm text-slate-500">{link.parent_email}</p><p className="mt-1 text-sm text-slate-700">Student: {link.student_name} · {link.student_registration_number}</p></div><Button onClick={() => void verifyParent(link)} disabled={busy === link.id}>Verify relationship</Button></CardContent></Card>)}
        </section>
      </div>
    </main>
  )
}
