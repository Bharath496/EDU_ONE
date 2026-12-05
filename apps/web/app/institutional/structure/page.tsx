'use client'

import { FormEvent, useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { ArrowLeft, Building2, GraduationCap, Users } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Card, CardContent } from '@/components/ui/Card'
import { api } from '@/lib/api'
import { useAuthStore } from '@/lib/auth-store'

type Department = { id: string; code: string; name: string }
type Programme = { id: string; department_id: string; code: string; name: string; award_level: string; duration_semesters: number }
type AcademicClass = { id: string; department_id: string; programme_id?: string | null; code: string; name: string; academic_year: string; semester: number; section?: string | null; advisor_user_id?: string | null }
type StaffUser = { id: string; name: string; email: string }

export default function AcademicStructurePage() {
  const router = useRouter()
  const { user, token, isAuthenticated, isLoading } = useAuthStore()
  const [departments, setDepartments] = useState<Department[]>([])
  const [programmes, setProgrammes] = useState<Programme[]>([])
  const [classes, setClasses] = useState<AcademicClass[]>([])
  const [advisors, setAdvisors] = useState<StaffUser[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [departmentCode, setDepartmentCode] = useState('')
  const [departmentName, setDepartmentName] = useState('')
  const [programmeDepartment, setProgrammeDepartment] = useState('')
  const [programmeCode, setProgrammeCode] = useState('')
  const [programmeName, setProgrammeName] = useState('')
  const [awardLevel, setAwardLevel] = useState('UG')
  const [duration, setDuration] = useState('6')
  const [classDepartment, setClassDepartment] = useState('')
  const [classProgramme, setClassProgramme] = useState('')
  const [classCode, setClassCode] = useState('')
  const [className, setClassName] = useState('')
  const [academicYear, setAcademicYear] = useState('2026-2027')
  const [semester, setSemester] = useState('1')
  const [section, setSection] = useState('A')
  const [advisorId, setAdvisorId] = useState('')
  const canManage = user?.role === 'College Admin'

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const [departmentRows, programmeRows, classRows] = await Promise.all([
        api.getAcademicDepartments(), api.getAcademicProgrammes(), api.getAcademicClasses(),
      ])
      setDepartments(departmentRows); setProgrammes(programmeRows); setClasses(classRows)
      if (departmentRows.length) {
        setProgrammeDepartment(current => current || departmentRows[0].id)
        setClassDepartment(current => current || departmentRows[0].id)
      }
      if (canManage) {
        const response = await api.getInstitutionalUsers({ role: 'Class Advisor', limit: 100 })
        setAdvisors(response.items || [])
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Unable to load academic structure.')
    } finally { setLoading(false) }
  }, [canManage])

  useEffect(() => {
    if (isLoading) return
    if (!isAuthenticated || !user || !token || token === 'demo-session') { router.replace('/'); return }
    void load()
  }, [isAuthenticated, isLoading, load, router, token, user])

  const submit = async (event: FormEvent<HTMLFormElement>, kind: 'department' | 'programme' | 'class') => {
    event.preventDefault(); setSaving(true); setError(''); setSuccess('')
    try {
      if (kind === 'department') {
        await api.createAcademicDepartment({ code: departmentCode, name: departmentName })
        setDepartmentCode(''); setDepartmentName(''); setSuccess('Department created.')
      } else if (kind === 'programme') {
        await api.createAcademicProgramme({ department_id: programmeDepartment, code: programmeCode, name: programmeName, award_level: awardLevel, duration_semesters: Number(duration) })
        setProgrammeCode(''); setProgrammeName(''); setSuccess('Programme created.')
      } else {
        await api.createAcademicClass({
          department_id: classDepartment, ...(classProgramme ? { programme_id: classProgramme } : {}),
          code: classCode, name: className, academic_year: academicYear,
          semester: Number(semester), section, ...(advisorId ? { advisor_user_id: advisorId } : {}),
        })
        setClassCode(''); setClassName(''); setSuccess('Class and section created.')
      }
      await load()
    } catch (err: any) { setError(err?.response?.data?.detail || 'Unable to save academic structure.') }
    finally { setSaving(false) }
  }

  if (isLoading || loading) return <main className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500">Loading academic structure...</main>

  return (
    <main className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4">
          <div><Link href="/institutional" className="inline-flex items-center gap-2 text-sm text-indigo-600"><ArrowLeft className="h-4 w-4" /> Workspace</Link><h1 className="mt-2 text-xl font-bold text-slate-950">Academic structure</h1><p className="text-sm text-slate-500">Departments, programmes, classes and sections</p></div>
          <div className="flex items-center gap-4 text-sm text-slate-600"><span>{departments.length} departments</span><span>{programmes.length} programmes</span><span>{classes.length} classes</span></div>
        </div>
      </header>
      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        {success && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700">{success}</p>}
        {canManage && <div className="grid gap-5 lg:grid-cols-3">
          <Card><CardContent className="p-5">
            <div className="flex items-center gap-2"><Building2 className="h-5 w-5 text-indigo-600" /><h2 className="font-semibold">Add department</h2></div>
            <form onSubmit={e => void submit(e, 'department')} className="mt-4 space-y-3">
              <label className="block text-sm">Department code<input required maxLength={24} value={departmentCode} onChange={e => setDepartmentCode(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="AIML" /></label>
              <label className="block text-sm">Department name<input required minLength={2} maxLength={140} value={departmentName} onChange={e => setDepartmentName(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="Artificial Intelligence and ML" /></label>
              <Button type="submit" disabled={saving} className="w-full">Create department</Button>
            </form>
          </CardContent></Card>
          <Card><CardContent className="p-5">
            <div className="flex items-center gap-2"><GraduationCap className="h-5 w-5 text-indigo-600" /><h2 className="font-semibold">Add programme</h2></div>
            <form onSubmit={e => void submit(e, 'programme')} className="mt-4 space-y-3">
              <label className="block text-sm">Department<select required value={programmeDepartment} onChange={e => setProgrammeDepartment(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3">{departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
              <label className="block text-sm">Programme code<input required value={programmeCode} onChange={e => setProgrammeCode(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="BSC-AIML" /></label>
              <label className="block text-sm">Programme name<input required value={programmeName} onChange={e => setProgrammeName(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="B.Sc Artificial Intelligence and ML" /></label>
              <div className="grid grid-cols-2 gap-3"><label className="block text-sm">Award<select value={awardLevel} onChange={e => setAwardLevel(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-2"><option>UG</option><option>PG</option><option>Diploma</option><option>Certificate</option><option>PhD</option></select></label><label className="block text-sm">Semesters<input type="number" min={1} max={16} value={duration} onChange={e => setDuration(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" /></label></div>
              <Button type="submit" disabled={saving || !departments.length} className="w-full">Create programme</Button>
            </form>
          </CardContent></Card>
          <Card><CardContent className="p-5">
            <div className="flex items-center gap-2"><Users className="h-5 w-5 text-indigo-600" /><h2 className="font-semibold">Add class / section</h2></div>
            <form onSubmit={e => void submit(e, 'class')} className="mt-4 space-y-3">
              <label className="block text-sm">Department<select required value={classDepartment} onChange={e => { setClassDepartment(e.target.value); setClassProgramme('') }} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3">{departments.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
              <label className="block text-sm">Programme<select value={classProgramme} onChange={e => setClassProgramme(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-3"><option value="">No programme linked</option>{programmes.filter(p => p.department_id === classDepartment).map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
              <label className="block text-sm">Class code<input required value={classCode} onChange={e => setClassCode(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="AIML-2026-5A" /></label>
              <label className="block text-sm">Class name<input required value={className} onChange={e => setClassName(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" placeholder="B.Sc AIML Semester 5" /></label>
              <div className="grid grid-cols-2 gap-3"><label className="block text-sm">Academic year<input required value={academicYear} onChange={e => setAcademicYear(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" /></label><label className="block text-sm">Semester<input required type="number" min={1} max={12} value={semester} onChange={e => setSemester(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" /></label></div>
              <div className="grid grid-cols-2 gap-3"><label className="block text-sm">Section<input value={section} onChange={e => setSection(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 px-3" /></label><label className="block text-sm">Class advisor<select value={advisorId} onChange={e => setAdvisorId(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-slate-300 bg-white px-2"><option value="">Unassigned</option>{advisors.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></label></div>
              <Button type="submit" disabled={saving || !departments.length} className="w-full">Create class</Button>
            </form>
          </CardContent></Card>
        </div>}
        <div className="grid gap-5 lg:grid-cols-3">
          <Card><CardContent className="p-5"><h2 className="font-semibold">Departments</h2><div className="mt-3 space-y-2">{departments.map(d => <div key={d.id} className="rounded-lg border border-slate-200 p-3"><p className="font-medium">{d.name}</p><p className="text-xs text-slate-500">{d.code}</p></div>)}{!departments.length && <p className="text-sm text-slate-500">No departments available.</p>}</div></CardContent></Card>
          <Card><CardContent className="p-5"><h2 className="font-semibold">Programmes</h2><div className="mt-3 space-y-2">{programmes.map(p => <div key={p.id} className="rounded-lg border border-slate-200 p-3"><p className="font-medium">{p.name}</p><p className="text-xs text-slate-500">{p.code} · {p.award_level} · {p.duration_semesters} semesters</p></div>)}{!programmes.length && <p className="text-sm text-slate-500">No programmes available.</p>}</div></CardContent></Card>
          <Card><CardContent className="p-5"><h2 className="font-semibold">Classes and sections</h2><div className="mt-3 space-y-2">{classes.map(c => <div key={c.id} className="rounded-lg border border-slate-200 p-3"><p className="font-medium">{c.name}</p><p className="text-xs text-slate-500">{c.code} · {c.academic_year} · Semester {c.semester}{c.section ? ' · Section ' + c.section : ''}</p></div>)}{!classes.length && <p className="text-sm text-slate-500">No classes available.</p>}</div></CardContent></Card>
        </div>
      </div>
    </main>
  )
}
