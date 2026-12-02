'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import {
  ArrowRight, BookOpen, CalendarCheck, ChartNoAxesCombined, GraduationCap,
  Landmark, LibraryBig, ShieldCheck, Users, WalletCards, ClipboardCheck,
  MessageSquareText, Menu
} from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { useAuthStore } from '@/lib/auth-store'

const modules = [
  { icon: Users, title: 'People & administration', detail: 'Student and staff records, departments, roles and institutional access.' },
  { icon: GraduationCap, title: 'Academic operations', detail: 'Programmes, classes, timetables, coursework and academic progress.' },
  { icon: CalendarCheck, title: 'Attendance', detail: 'Attendance registers, session records and actionable summaries.' },
  { icon: ClipboardCheck, title: 'Examinations', detail: 'Exam schedules, assessments, marks and result workflows.' },
  { icon: WalletCards, title: 'Fees & accounts', detail: 'Fee structures, student ledgers, payments and outstanding balances.' },
  { icon: LibraryBig, title: 'Library & resources', detail: 'Catalogues, circulation, inventory and resource tracking.' },
  { icon: MessageSquareText, title: 'Campus communication', detail: 'Notices, announcements and role-relevant updates.' },
  { icon: ChartNoAxesCombined, title: 'Reports & insights', detail: 'Operational reports and institution-level visibility.' },
]

export default function HomePage() {
  const router = useRouter()
  const { isAuthenticated, isLoading, token } = useAuthStore()

  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace(token && token !== 'demo-session' ? '/institutional' : '/dashboard')
    }
  }, [isAuthenticated, isLoading, router, token])

  if (isLoading || isAuthenticated) {
    return <main className="flex min-h-screen items-center justify-center bg-[#f6f8fc]"><div className="flex items-center gap-3 text-sm font-medium text-slate-500"><span className="h-2.5 w-2.5 animate-pulse rounded-full bg-indigo-600" />Opening your EDU_ONE workspace</div></main>
  }

  return (
    <main className="min-h-screen overflow-hidden bg-[#f7f8fc] text-slate-950">
      <header className="relative z-10 border-b border-slate-200/80 bg-white/90 backdrop-blur-xl">
        <div className="mx-auto flex h-[76px] max-w-7xl items-center justify-between px-5 lg:px-8">
          <Link href="/" className="flex items-center gap-3" aria-label="EDU_ONE home">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#172554] text-sm font-black tracking-tight text-white shadow-lg shadow-indigo-950/15">E1</span>
            <span><span className="block text-[17px] font-bold tracking-tight">EDU_ONE</span><span className="block text-[10px] font-semibold uppercase tracking-[.19em] text-slate-500">Institution management</span></span>
          </Link>
          <nav className="hidden items-center gap-8 text-sm font-medium text-slate-600 md:flex">
            <a href="#platform" className="transition hover:text-indigo-700">Platform</a>
            <a href="#modules" className="transition hover:text-indigo-700">Modules</a>
            <a href="#access" className="transition hover:text-indigo-700">Access & security</a>
          </nav>
          <div className="flex items-center gap-2">
            <Link href="/apply-institution" className="hidden rounded-xl px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-indigo-50 hover:text-indigo-700 lg:inline-flex">For institutions</Link>
            <Button variant="ghost" onClick={() => router.push('/auth/sign-in')} className="hidden text-slate-700 sm:inline-flex">Sign in</Button>
            <Button onClick={() => router.push('/auth/sign-up')} className="h-10 gap-2 rounded-xl bg-[#263b80] px-4 text-white shadow-sm hover:bg-[#1d2f69]">Request access <ArrowRight className="h-4 w-4" /></Button>
          </div>
        </div>
      </header>

      <section className="relative">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_78%_18%,rgba(99,102,241,.14),transparent_32%),radial-gradient(ellipse_at_12%_80%,rgba(14,165,233,.09),transparent_30%)]" />
        <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-5 pb-20 pt-16 lg:grid-cols-[1.02fr_.98fr] lg:px-8 lg:pb-28 lg:pt-24">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white px-3.5 py-2 text-xs font-semibold text-indigo-800 shadow-sm"><Landmark className="h-3.5 w-3.5" /> One connected institutional workspace</div>
            <h1 className="mt-7 max-w-3xl text-[clamp(2.7rem,5.5vw,4.6rem)] font-semibold leading-[1.06] tracking-[-.055em] text-slate-950">Run your institution with <span className="text-indigo-700">clarity and control.</span></h1>
            <p className="mt-6 max-w-xl text-[16px] leading-8 text-slate-600">EDU_ONE brings academic administration, campus operations and communication into one structured workspace — with access designed around each institutional role.</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button onClick={() => router.push('/auth/sign-up')} className="h-12 gap-2 rounded-xl bg-[#263b80] px-6 text-white shadow-lg shadow-indigo-950/10 hover:bg-[#1d2f69]">Get started <ArrowRight className="h-4 w-4" /></Button>
              <Button variant="outline" onClick={() => router.push('/auth/sign-in')} className="h-12 rounded-xl border-slate-300 bg-white px-6 text-slate-800 hover:bg-slate-50">Institution sign in</Button>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3 text-xs font-medium text-slate-500">
              <span className="inline-flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-emerald-700" /> Role-based permissions</span>
              <span className="inline-flex items-center gap-2"><Users className="h-4 w-4 text-emerald-700" /> Approval-based onboarding</span>
              <span className="inline-flex items-center gap-2"><Landmark className="h-4 w-4 text-emerald-700" /> Institution-separated data</span>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-[590px]" id="platform">
            <div className="absolute -inset-6 rounded-[2.5rem] bg-gradient-to-br from-indigo-200/60 via-sky-100/50 to-transparent blur-2xl" />
            <div className="relative rounded-[1.7rem] border border-slate-200 bg-white p-3 shadow-[0_28px_90px_-35px_rgba(30,41,99,.28)]">
              <div className="flex items-center justify-between border-b border-slate-100 px-4 pb-4 pt-2">
                <div className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-rose-400"/><span className="h-2.5 w-2.5 rounded-full bg-amber-400"/><span className="h-2.5 w-2.5 rounded-full bg-emerald-400"/></div>
                <span className="text-[10px] font-semibold uppercase tracking-[.17em] text-slate-400">Institution workspace</span>
                <span className="h-7 w-7 rounded-full bg-indigo-50" />
              </div>
              <div className="grid grid-cols-[112px_1fr] gap-3 p-3 sm:grid-cols-[138px_1fr] sm:gap-4 sm:p-4">
                <aside className="rounded-xl bg-[#172554] p-3 text-white">
                  <div className="mb-6 flex items-center gap-2"><span className="flex h-7 w-7 items-center justify-center rounded-lg bg-white/15 text-[10px] font-bold">E1</span><span className="text-[10px] font-bold tracking-wide">EDU_ONE</span></div>
                  {['Overview','Students','Academics','Attendance','Exams','Finance','Reports'].map((item,i)=><div key={item} className={`mb-1 rounded-lg px-2 py-2 text-[9px] font-medium sm:text-[10px] ${i===0?'bg-white/15 text-white':'text-indigo-100/70'}`}>{item}</div>)}
                </aside>
                <div className="min-w-0 py-1">
                  <div className="flex items-start justify-between gap-2"><div><p className="text-[9px] font-semibold uppercase tracking-[.15em] text-indigo-600">Overview</p><p className="mt-1 text-sm font-bold tracking-tight text-slate-900 sm:text-lg">Institution dashboard</p><p className="mt-1 text-[9px] text-slate-400 sm:text-[10px]">Your operations, in one place</p></div><span className="rounded-lg border border-slate-200 px-2 py-1 text-[8px] font-semibold text-slate-500 sm:text-[9px]">Today</span></div>
                  <div className="mt-4 grid grid-cols-2 gap-2 sm:gap-3">
                    {[['Academic records','Structured'],['Daily attendance','Tracked'],['Campus finance','Managed'],['Institution users','Controlled']].map(([label,value],i)=><div key={label} className="rounded-xl border border-slate-100 bg-slate-50/80 p-2.5 sm:p-3"><div className="mb-2 flex h-6 w-6 items-center justify-center rounded-lg bg-indigo-100 text-indigo-700">{[<GraduationCap key="a" className="h-3.5 w-3.5"/>,<CalendarCheck key="b" className="h-3.5 w-3.5"/>,<WalletCards key="c" className="h-3.5 w-3.5"/>,<ShieldCheck key="d" className="h-3.5 w-3.5"/>][i]}</div><p className="text-[8px] text-slate-500 sm:text-[9px]">{label}</p><p className="mt-1 text-[10px] font-bold text-slate-800 sm:text-xs">{value}</p></div>)}
                  </div>
                  <div className="mt-3 rounded-xl border border-slate-100 p-3"><div className="flex items-center justify-between"><p className="text-[9px] font-semibold text-slate-700 sm:text-[10px]">Operational activity</p><span className="text-[8px] text-slate-400">Activity feed</span></div><div className="mt-3 space-y-3">{['Academic records stay organised','Role access follows approval','Teams work from shared information'].map((item,i)=><div key={item} className="flex items-center gap-2"><span className="h-2 w-2 rounded-full bg-indigo-500"/><span className="text-[8px] text-slate-500 sm:text-[9px]">{item}</span></div>)}</div></div>
                </div>
              </div>
              <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3"><span className="text-[9px] text-slate-400">Designed for connected campus operations</span><span className="inline-flex items-center gap-1 text-[9px] font-semibold text-emerald-700"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500"/> Secure access flow</span></div>
            </div>
          </div>
        </div>
      </section>

      <section id="modules" className="border-y border-slate-200 bg-white py-20">
        <div className="mx-auto max-w-7xl px-5 lg:px-8">
          <div className="max-w-2xl"><p className="text-xs font-bold uppercase tracking-[.2em] text-indigo-700">One platform, connected workflows</p><h2 className="mt-4 text-3xl font-semibold tracking-[-.04em] text-slate-950 sm:text-4xl">The essential systems of a college, working together.</h2><p className="mt-4 text-sm leading-7 text-slate-600">A consistent experience across departments, with information and permissions organised by responsibility.</p></div>
          <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{modules.map(({icon:Icon,title,detail},i)=><article key={title} className="group rounded-2xl border border-slate-200 bg-white p-5 transition duration-200 hover:-translate-y-1 hover:border-indigo-200 hover:shadow-[0_18px_45px_-30px_rgba(30,41,99,.3)]"><span className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-50 text-indigo-700 transition group-hover:bg-indigo-700 group-hover:text-white"><Icon className="h-5 w-5"/></span><h3 className="mt-5 text-sm font-semibold text-slate-900">{title}</h3><p className="mt-2 text-xs leading-6 text-slate-500">{detail}</p></article>)}</div>
        </div>
      </section>

      <section id="access" className="bg-[#f7f8fc] py-20">
        <div className="mx-auto grid max-w-7xl gap-12 px-5 lg:grid-cols-2 lg:items-center lg:px-8">
          <div><p className="text-xs font-bold uppercase tracking-[.2em] text-indigo-700">Built around responsibility</p><h2 className="mt-4 text-3xl font-semibold tracking-[-.04em] text-slate-950 sm:text-4xl">The right access for the right people.</h2><p className="mt-4 max-w-xl text-sm leading-7 text-slate-600">Applicants request the position relevant to them. An authorised institution administrator reviews the request before access is granted. Permissions are enforced by role and institution.</p></div>
          <div className="grid gap-3 sm:grid-cols-2">{[['01','Request access','Select your institution and requested role.'],['02','Administrator review','Your institution verifies and reviews the request.'],['03','Secure sign in','Approved users sign in to their authorised workspace.'],['04','Role-based workspace','Tools and records follow your assigned permissions.']].map(([n,title,detail])=><div key={n} className="rounded-2xl border border-slate-200 bg-white p-5"><p className="text-xs font-bold text-indigo-700">{n}</p><h3 className="mt-3 text-sm font-semibold text-slate-900">{title}</h3><p className="mt-2 text-xs leading-6 text-slate-500">{detail}</p></div>)}</div>
        </div>
      </section>

      <section className="px-5 py-16 lg:px-8"><div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-7 rounded-[1.75rem] bg-[#172554] px-7 py-10 text-white sm:px-10 lg:flex-row lg:items-center"><div><p className="text-xs font-bold uppercase tracking-[.2em] text-indigo-200">EDU_ONE</p><h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">Bring your institution into one workspace.</h2><p className="mt-2 max-w-xl text-sm leading-6 text-indigo-100/75">Start by requesting access to your institution.</p></div><Button onClick={()=>router.push('/auth/sign-up')} className="h-12 shrink-0 gap-2 rounded-xl bg-white px-6 text-[#172554] hover:bg-indigo-50">Request access <ArrowRight className="h-4 w-4"/></Button></div></section>
      <footer className="border-t border-slate-200 bg-white"><div className="mx-auto flex max-w-7xl flex-col gap-3 px-5 py-7 text-xs text-slate-500 sm:flex-row sm:items-center sm:justify-between lg:px-8"><span className="font-semibold tracking-wide text-slate-800">EDU_ONE</span><span>Institution management workspace</span><Link href="/platform/sign-in" className="font-medium text-indigo-700 hover:text-indigo-900">Platform Office</Link><span>© {new Date().getFullYear()} EDU_ONE</span></div></footer>
    </main>
  )
}
