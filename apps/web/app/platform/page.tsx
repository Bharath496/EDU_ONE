'use client'

import { useCallback, useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { Building2, CheckCircle2, CircleAlert, Crown, FileText, LogOut, RefreshCw, ShieldCheck } from 'lucide-react'
import { api } from '@/lib/api'

type Owner = { id: string; email: string; name: string; title: string; role: string }
type Application = { id: string; application_number: string; institution_name: string; institution_type: string; official_email: string; official_website?: string; official_address: string; representative_name: string; representative_email: string; representative_phone: string; affiliation_details?: string; message?: string; status: string; review_note?: string; created_at: string }
type Institution = { id: string; name: string; code: string; is_active: boolean; onboarding_status: string; has_college_admin: boolean; created_at: string }
type Audit = { id: string; action: string; resource_type: string; resource_id?: string | null; created_at: string; details: Record<string, unknown> }

export default function PlatformOwnerDashboard() {
  const router = useRouter()
  const [owner, setOwner] = useState<Owner | null>(null)
  const [applications, setApplications] = useState<Application[]>([])
  const [institutions, setInstitutions] = useState<Institution[]>([])
  const [audit, setAudit] = useState<Audit[]>([])
  const [codes, setCodes] = useState<Record<string, string>>({})
  const [notes, setNotes] = useState<Record<string, string>>({})
  const [inviteNames, setInviteNames] = useState<Record<string, string>>({})
  const [inviteEmails, setInviteEmails] = useState<Record<string, string>>({})
  const [inviteLinks, setInviteLinks] = useState<Record<string, { email: string; url: string; expiresAt: string }>>({})
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const load = useCallback(async () => {
    setError('')
    const [apps, schools, events] = await Promise.all([
      api.getPlatformApplications('all'),
      api.getPlatformInstitutions(),
      api.getPlatformAudit(),
    ])
    setApplications(apps.items || [])
    setInstitutions(schools.items || [])
    setInviteEmails(current => {
      const abc = (schools.items || []).find((item: Institution) => item.code === 'ABC')
      return abc && !current[abc.id] ? { ...current, [abc.id]: 'draken.bharath@gmail.com' } : current
    })
    setAudit(events.items || [])
  }, [])

  useEffect(() => {
    let live = true
    const start = async () => {
      try {
        await api.refreshPlatformSession()
        const profile = await api.getPlatformMe()
        if (!live) return
        setOwner(profile)
        await load()
      } catch {
        if (live) router.replace('/platform/sign-in')
      } finally {
        if (live) setLoading(false)
      }
    }
    void start()
    return () => { live = false }
  }, [load, router])

  const decide = async (application: Application, decision: 'under_review' | 'info_requested' | 'approved' | 'rejected') => {
    setBusy(application.id)
    setError('')
    setMessage('')
    try {
      await api.decidePlatformApplication(application.id, {
        decision,
        review_note: notes[application.id] || undefined,
        institution_code: decision === 'approved' ? codes[application.id] : undefined,
      })
      setMessage(decision === 'approved' ? 'Institution approved. Invite its first College Administrator below.' : 'Application decision saved.')
      await load()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Could not update this application.')
    } finally { setBusy('') }
  }

  const invite = async (institution: Institution) => {
    setBusy(institution.id)
    setError('')
    setMessage('')
    try {
      const result = await api.inviteFirstCollegeAdmin(institution.id, {
        full_name: inviteNames[institution.id] || '',
        email: inviteEmails[institution.id] || '',
      })
      if (result.delivery === 'manual' && result.invitation_url) {
        setInviteLinks(old => ({
          ...old,
          [institution.id]: {
            email: result.email,
            url: result.invitation_url,
            expiresAt: result.expires_at,
          },
        }))
        setMessage('Invitation created. Send the secure setup link using Gmail; it expires in 48 hours.')
      } else {
        setInviteLinks(old => {
          const next = { ...old }
          delete next[institution.id]
          return next
        })
        setMessage('Administrator invitation email sent.')
      }
      await load()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Could not send the administrator invitation.')
    } finally { setBusy('') }
  }

  const toggleInstitution = async (institution: Institution) => {
    const reason = window.prompt(institution.is_active ? 'Reason for suspending this institution:' : 'Reason for reactivating this institution:')
    if (!reason || reason.trim().length < 5) return
    setBusy(institution.id)
    setError('')
    try {
      await api.setPlatformInstitutionStatus(institution.id, { is_active: !institution.is_active, reason: reason.trim() })
      setMessage('Institution status updated.')
      await load()
    } catch (err: any) { setError(err?.response?.data?.detail || 'Could not update institution status.') }
    finally { setBusy('') }
  }

  const signOut = async () => {
    try { await api.logoutPlatform() } finally { router.replace('/platform/sign-in') }
  }

  if (loading) return <main className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">Loading platform workspace...</main>

  const pending = applications.filter(item => !['approved', 'rejected'].includes(item.status))
  const awaitingAdmin = institutions.filter(item => !item.has_college_admin && (item.onboarding_status === 'awaiting_admin' || item.onboarding_status === 'active'))

  return (
    <main className="min-h-screen bg-[#f5f7fb] text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 px-5 py-5 sm:flex-row sm:items-center sm:justify-between lg:px-8">
          <div className="flex items-center gap-3"><div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-slate-900 text-amber-300"><Crown className="h-5 w-5" /></div><div><p className="text-[11px] font-bold uppercase tracking-[.17em] text-indigo-700">EDU_ONE · Platform Office</p><h1 className="text-xl font-semibold">{owner?.name || 'Platform Owner'}</h1><p className="text-xs text-slate-500">{owner?.title} · {owner?.email}</p></div></div>
          <button onClick={signOut} className="inline-flex items-center gap-2 self-start rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 sm:self-auto"><LogOut className="h-4 w-4" /> Sign out</button>
        </div>
      </header>
      <div className="mx-auto max-w-7xl px-5 py-8 lg:px-8">
        {error && <p role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
        {message && <p role="status" className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{message}</p>}
        <div className="mb-7 grid gap-4 sm:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Institutions</p><p className="mt-2 text-3xl font-semibold tabular-nums">{institutions.length}</p><p className="mt-1 text-xs text-slate-400">Database-backed tenants</p></div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Applications awaiting review</p><p className="mt-2 text-3xl font-semibold tabular-nums">{pending.length}</p><p className="mt-1 text-xs text-slate-400">Submitted, under review or clarification requested</p></div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5"><p className="text-sm text-slate-500">Awaiting first administrator</p><p className="mt-2 text-3xl font-semibold tabular-nums">{awaitingAdmin.length}</p><p className="mt-1 text-xs text-slate-400">Approved institutions not yet activated</p></div>
        </div>
        <div className="mb-7 flex flex-col gap-2 rounded-2xl border border-indigo-100 bg-indigo-50/70 p-4 sm:flex-row sm:items-start"><ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-indigo-700" /><p className="text-sm leading-6 text-indigo-950"><strong>Platform authority boundary:</strong> You authorize institutions, manage onboarding and platform access. College academic, student, staff and financial records remain private to each institution unless a separate, audited support workflow is introduced.</p></div>

        <section className="mb-8 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="mb-5 flex items-center justify-between gap-3"><div><h2 className="text-lg font-semibold">Institution applications</h2><p className="mt-1 text-sm text-slate-500">Review new college requests before creating an institution.</p></div><button onClick={() => void load()} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50"><RefreshCw className="h-4 w-4" /> Refresh</button></div>
          {applications.length === 0 && <p className="rounded-xl bg-slate-50 p-5 text-sm text-slate-500">No institution applications yet.</p>}
          <div className="space-y-4">
            {applications.map(item => <article key={item.id} className="rounded-xl border border-slate-200 p-4">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between"><div><p className="text-xs font-semibold tracking-wide text-indigo-700">{item.application_number} · {item.status.replace('_', ' ')}</p><h3 className="mt-1 text-base font-semibold">{item.institution_name}</h3><p className="text-sm text-slate-500">{item.institution_type} · {item.official_email}</p></div><span className="text-xs text-slate-400">{new Date(item.created_at).toLocaleDateString()}</span></div>
              <div className="mt-3 grid gap-3 text-sm sm:grid-cols-2"><p><span className="text-slate-400">Representative</span><br />{item.representative_name} · {item.representative_email}</p><p><span className="text-slate-400">Phone</span><br />{item.representative_phone}</p><p className="sm:col-span-2"><span className="text-slate-400">Address</span><br />{item.official_address}</p>{item.affiliation_details && <p className="sm:col-span-2"><span className="text-slate-400">Affiliation</span><br />{item.affiliation_details}</p>}{item.message && <p className="sm:col-span-2"><span className="text-slate-400">Message</span><br />{item.message}</p>}</div>
              {!['approved', 'rejected'].includes(item.status) && <div className="mt-4 grid gap-2 border-t border-slate-100 pt-4"><textarea value={notes[item.id] || ''} onChange={event => setNotes(old => ({ ...old, [item.id]: event.target.value }))} placeholder="Review note (optional)" rows={2} className="w-full rounded-xl border border-slate-200 p-3 text-sm outline-none focus:border-indigo-500" /><div className="flex flex-col gap-2 sm:flex-row"><input value={codes[item.id] || ''} onChange={event => setCodes(old => ({ ...old, [item.id]: event.target.value.toUpperCase().replace(/[^A-Z0-9_-]/g, '') }))} placeholder="Institution code required for approval" className="h-10 min-w-0 flex-1 rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-indigo-500" /><button disabled={busy === item.id} onClick={() => void decide(item, 'under_review')} className="rounded-lg border border-slate-200 px-3 py-2 text-sm hover:bg-slate-50 disabled:opacity-50">Mark reviewing</button><button disabled={busy === item.id} onClick={() => void decide(item, 'info_requested')} className="rounded-lg border border-amber-200 px-3 py-2 text-sm text-amber-800 hover:bg-amber-50 disabled:opacity-50">Request details</button><button disabled={busy === item.id || !(codes[item.id] || '').trim()} onClick={() => void decide(item, 'approved')} className="rounded-lg bg-indigo-700 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-50">Approve</button><button disabled={busy === item.id} onClick={() => void decide(item, 'rejected')} className="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-700 hover:bg-red-50 disabled:opacity-50">Reject</button></div></div>}
            </article>)}
          </div>
        </section>

        <section className="mb-8 rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="mb-5"><h2 className="text-lg font-semibold">Institution directory</h2><p className="mt-1 text-sm text-slate-500">Activate or suspend institutions. Invite the first administrator for newly approved or already-active institutions that do not yet have one.</p></div>
          {institutions.length === 0 ? <p className="rounded-xl bg-slate-50 p-5 text-sm text-slate-500">No institution tenants yet.</p> : <div className="space-y-3">{institutions.map(item => <div key={item.id} className="flex flex-col gap-3 rounded-xl border border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between"><div className="flex items-start gap-3"><Building2 className="mt-1 h-5 w-5 text-slate-400" /><div><p className="font-semibold">{item.name}</p><p className="text-sm text-slate-500">Code {item.code} · {item.onboarding_status.replace('_', ' ')} · {item.is_active ? 'Active' : 'Inactive'}</p></div></div>{!item.has_college_admin && (item.onboarding_status === 'awaiting_admin' || (item.onboarding_status === 'active' && item.is_active)) ? <div className="grid gap-2 sm:min-w-[420px] sm:grid-cols-2"><input value={inviteNames[item.id] || ''} onChange={event => setInviteNames(old => ({ ...old, [item.id]: event.target.value }))} placeholder="First admin full name" className="h-10 rounded-lg border border-slate-200 px-3 text-sm" /><input value={inviteEmails[item.id] || ''} onChange={event => setInviteEmails(old => ({ ...old, [item.id]: event.target.value }))} type="email" placeholder="Admin email" className="h-10 rounded-lg border border-slate-200 px-3 text-sm" /><button disabled={busy === item.id || !(inviteNames[item.id] || '').trim() || !(inviteEmails[item.id] || '').trim()} onClick={() => void invite(item)} className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50 sm:col-span-2">Send first admin invitation</button>{inviteLinks[item.id] && <div className="sm:col-span-2 rounded-xl border border-amber-200 bg-amber-50 p-3"><p className="text-xs font-semibold text-amber-900">Manual delivery · single-use link</p><p className="mt-1 break-all text-xs text-amber-800">{inviteLinks[item.id].url}</p><p className="mt-1 text-xs text-amber-700">Expires {new Date(inviteLinks[item.id].expiresAt).toLocaleString()}. Anyone with this link can claim the first administrator account, so send it only to the intended recipient.</p><div className="mt-3 flex flex-wrap gap-2"><button onClick={() => void navigator.clipboard.writeText(inviteLinks[item.id].url).then(() => setMessage('Invitation link copied.')).catch(() => setError('Could not copy the invitation link; select and copy it manually.'))} className="rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs font-semibold text-amber-900">Copy secure link</button><a href={`https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(inviteLinks[item.id].email)}&su=${encodeURIComponent('Your EDU_ONE College Administrator invitation')}&body=${encodeURIComponent(`You have been invited to become the first College Administrator for ${item.name} (${item.code}) on EDU_ONE.\n\nUse this single-use link within 48 hours to create your account:\n${inviteLinks[item.id].url}\n\nIf you did not expect this invitation, ignore this email.`)}`} target="_blank" rel="noopener noreferrer" className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white">Open Gmail draft</a></div></div>}</div> : <div className="flex items-center gap-2"><span className="text-xs text-slate-500">{item.has_college_admin ? 'College Admin assigned' : 'No admin invitation available while institution is suspended'}</span><button disabled={busy === item.id || item.onboarding_status !== 'active'} onClick={() => void toggleInstitution(item)} className="self-start rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-50">{item.is_active ? 'Suspend institution' : 'Reactivate institution'}</button></div>}</div>)}</div>}
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6">
          <div className="mb-4 flex items-center gap-2"><FileText className="h-5 w-5 text-slate-500" /><h2 className="text-lg font-semibold">Platform audit history</h2></div>
          {audit.length === 0 ? <p className="text-sm text-slate-500">Platform audit events will appear here as actions are performed.</p> : <div className="divide-y divide-slate-100">{audit.map(item => <div key={item.id} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between"><div><p className="text-sm font-medium">{item.action}</p><p className="text-xs text-slate-400">{item.resource_type} · {item.resource_id || '—'}</p></div><time className="text-xs text-slate-400">{new Date(item.created_at).toLocaleString()}</time></div>)}</div>}
        </section>
        <p className="mt-6 flex items-center gap-2 text-xs text-slate-400"><CircleAlert className="h-4 w-4" /> Platform actions are recorded. Student records are not part of this workspace.</p>
      </div>
    </main>
  )
}
