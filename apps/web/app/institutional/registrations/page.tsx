'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Check, RefreshCw, ShieldCheck, X } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'
import { useAuthStore } from '@/lib/auth-store'

type Registration = { id: string; name: string; email: string; requested_role: string; created_at: string }

export default function RegistrationApprovalsPage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading } = useAuthStore()
  const [rows, setRows] = useState<Registration[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const result = await api.getRegistrationRequests('pending')
      setRows(Array.isArray(result.items) ? result.items : [])
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to load registration requests.') }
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
  return (
    <main className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white"><div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4"><div><Link href="/institutional" className="inline-flex items-center gap-2 text-sm text-slate-500"><ArrowLeft className="h-4 w-4" /> Workspace</Link><h1 className="mt-2 text-xl font-bold text-slate-950">Registration approvals</h1><p className="text-sm text-slate-500">Review requests before granting institutional access.</p></div><Button variant="outline" onClick={() => void load()} disabled={loading}><RefreshCw className="mr-2 h-4 w-4" />Refresh</Button></div></header>
      <div className="mx-auto max-w-5xl space-y-4 px-4 py-6">
        {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        {notice && <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}
        <Card><CardContent className="flex items-center justify-between p-5"><div><p className="text-sm text-slate-500">Pending requests</p><p className="text-3xl font-bold text-slate-950">{rows.length}</p></div><ShieldCheck className="h-8 w-8 text-indigo-600" /></CardContent></Card>
        {loading ? <p className="py-10 text-center text-sm text-slate-500">Loading requests...</p> : rows.length === 0 ? <Card><CardContent className="p-10 text-center"><p className="font-semibold text-slate-900">No pending registrations</p><p className="mt-1 text-sm text-slate-500">New requests will appear here for review.</p></CardContent></Card> : rows.map(row => <Card key={row.id}><CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"><div className="min-w-0"><p className="font-semibold text-slate-950">{row.name}</p><p className="mt-1 break-all text-sm text-slate-500">{row.email}</p><div className="mt-2 flex flex-wrap gap-2 text-xs"><span className="rounded-full bg-indigo-50 px-3 py-1 font-semibold text-indigo-700">{row.requested_role}</span><span className="rounded-full bg-slate-100 px-3 py-1 text-slate-600">Requested {new Date(row.created_at).toLocaleString()}</span></div></div><div className="flex shrink-0 gap-2"><Button onClick={() => void decide(row, 'approved')} disabled={busy === row.id} className="gap-2"><Check className="h-4 w-4" />Approve</Button><Button variant="outline" onClick={() => void decide(row, 'rejected')} disabled={busy === row.id} className="gap-2 text-red-700"><X className="h-4 w-4" />Reject</Button></div></CardContent></Card>)}
      </div>
    </main>
  )
}
