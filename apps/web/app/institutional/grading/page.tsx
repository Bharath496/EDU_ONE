'use client'

import { FormEvent, useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Plus, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'
import { useAuthStore } from '@/lib/auth-store'

type Band = { grade: string; min_percentage: string; max_percentage: string; grade_points: string; is_pass: boolean }

export default function GradingPolicyPage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading } = useAuthStore()
  const [name, setName] = useState('')
  const [bands, setBands] = useState<Band[]>([])
  const [configured, setConfigured] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const canManage = user?.role === 'College Admin'

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const response = await api.getGradingPolicy()
      setConfigured(Boolean(response.configured))
      setName(response.policy?.name || '')
      setBands((response.bands || []).map((band: any) => ({
        grade: band.grade,
        min_percentage: String(band.min_percentage),
        max_percentage: String(band.max_percentage),
        grade_points: String(band.grade_points),
        is_pass: Boolean(band.is_pass),
      })))
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to load the grading policy.')
    } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    if (isLoading) return
    if (!isAuthenticated || !user || !token || token === 'demo-session') { router.replace('/'); return }
    void load()
  }, [isAuthenticated, isLoading, load, router, token, user])

  const updateBand = (index: number, patch: Partial<Band>) => {
    setBands(current => current.map((band, i) => i === index ? { ...band, ...patch } : band))
  }

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setSaving(true); setError(''); setSuccess('')
    try {
      await api.saveGradingPolicy({
        name,
        bands: bands.map(band => ({
          grade: band.grade,
          min_percentage: Number(band.min_percentage),
          max_percentage: Number(band.max_percentage),
          grade_points: Number(band.grade_points),
          is_pass: band.is_pass,
        })),
      })
      setSuccess('Institution grading policy saved.')
      await load()
    } catch (err: any) {
      const detail = err?.response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Check that grade bands cover 0–100 without gaps or overlaps.')
    } finally { setSaving(false) }
  }

  if (isLoading || loading) return <main className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">Loading grading policy...</main>

  return (
    <main className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-5xl px-5 py-4">
          <Link href="/institutional" className="inline-flex items-center gap-2 text-sm text-indigo-600"><ArrowLeft className="h-4 w-4" /> Workspace</Link>
          <h1 className="mt-2 text-xl font-bold text-slate-950">Grading policy</h1>
          <p className="text-sm text-slate-500">Institution-defined grade bands and grade-point mapping</p>
        </div>
      </header>
      <div className="mx-auto max-w-5xl space-y-5 px-5 py-8">
        <Card><CardContent className="p-5">
          <h2 className="font-semibold text-slate-950">Official grading scale</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">No grading scale is assumed by the platform. Enter the scale approved by your institution. Bands must cover 0–100 without gaps or overlaps. The lower bound is inclusive; the upper bound is exclusive except for the final band, which includes 100.</p>
          {!configured && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">Not configured. Student GPA and CGPA remain unavailable until an authorized administrator saves the institution’s scale.</p>}
        </CardContent></Card>
        <Card><CardContent className="p-5">
          {error && <p role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          {success && <p role="status" className="mb-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{success}</p>}
          {canManage ? <form onSubmit={save} className="space-y-5">
            <label className="block text-sm font-medium">Policy name<input required minLength={2} maxLength={120} value={name} onChange={e => setName(e.target.value)} className="mt-1 h-11 w-full rounded-lg border border-slate-300 px-3" placeholder="e.g. 2026 Academic Regulations" /></label>
            <div className="flex items-center justify-between gap-3"><h3 className="font-semibold">Grade bands</h3><Button type="button" variant="outline" size="sm" onClick={() => setBands(current => [...current, { grade: '', min_percentage: '', max_percentage: '', grade_points: '', is_pass: true }])} className="gap-1"><Plus className="h-4 w-4" /> Add band</Button></div>
            <div className="space-y-3">
              {bands.map((band, index) => <div key={index} className="grid gap-3 rounded-xl border border-slate-200 p-3 sm:grid-cols-[1fr_1fr_1fr_1fr_auto_auto] sm:items-end">
                <label className="block text-xs font-medium text-slate-600">Grade<input required maxLength={8} value={band.grade} onChange={e => updateBand(index, { grade: e.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-2 text-sm" placeholder="A+" /></label>
                <label className="block text-xs font-medium text-slate-600">Min %<input required type="number" min="0" max="100" step="0.01" value={band.min_percentage} onChange={e => updateBand(index, { min_percentage: e.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-2 text-sm" /></label>
                <label className="block text-xs font-medium text-slate-600">Max %<input required type="number" min="0.01" max="100" step="0.01" value={band.max_percentage} onChange={e => updateBand(index, { max_percentage: e.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-2 text-sm" /></label>
                <label className="block text-xs font-medium text-slate-600">Grade points<input required type="number" min="0" max="10" step="0.01" value={band.grade_points} onChange={e => updateBand(index, { grade_points: e.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-2 text-sm" /></label>
                <label className="flex items-center gap-2 pb-2 text-xs text-slate-600"><input type="checkbox" checked={band.is_pass} onChange={e => updateBand(index, { is_pass: e.target.checked })} /> Pass</label>
                <Button type="button" variant="ghost" size="sm" onClick={() => setBands(current => current.filter((_, i) => i !== index))} aria-label="Remove grade band"><Trash2 className="h-4 w-4 text-red-600" /></Button>
              </div>)}
              {!bands.length && <p className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">No grade bands yet. Add the bands from your institution’s approved regulations.</p>}
            </div>
            <Button type="submit" disabled={saving || bands.length < 2 || !name.trim()}>{saving ? 'Saving...' : configured ? 'Update grading policy' : 'Save grading policy'}</Button>
          </form> : <div className="space-y-3">
            <h3 className="font-semibold">Configured grade bands</h3>
            {bands.length ? <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="border-b text-left text-slate-500"><th className="py-2">Grade</th><th>Percentage</th><th>Grade points</th><th>Result</th></tr></thead><tbody>{bands.map((band, i) => <tr key={i} className="border-b last:border-0"><td className="py-3 font-semibold">{band.grade}</td><td>{band.min_percentage}–{band.max_percentage}%</td><td>{band.grade_points}</td><td>{band.is_pass ? 'Pass' : 'Fail'}</td></tr>)}</tbody></table></div> : <p className="text-sm text-slate-500">The institution has not configured a grading policy.</p>}
          </div>}
        </CardContent></Card>
      </div>
    </main>
  )
}
