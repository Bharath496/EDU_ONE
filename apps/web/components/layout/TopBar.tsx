'use client'

import { ReactNode, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import { Bell, LogOut, Menu, Search, Settings, User } from 'lucide-react'
import { Avatar } from '@/components/ui/Avatar'
import { Button } from '@/components/ui/Button'
import { CommandPalette } from '@/components/ui/CommandPalette'
import { Dropdown, DropdownDivider, DropdownItem, DropdownMenu } from '@/components/ui/Dropdown'
import { useAuthStore } from '@/lib/auth-store'
import { api } from '@/lib/api'
import { useEduStore } from '@/lib/edu-store'
import { getInstitutionalNavigation, getQuickActions, getWorkspaceNavigation } from '@/lib/navigation'

interface TopBarProps {
  onMenuClick: () => void
  children?: ReactNode
}

export function TopBar({ onMenuClick }: TopBarProps) {
  const { user, token, isAuthenticated, clearAuth } = useAuthStore()
  const router = useRouter()
  const students = useEduStore((state) => state.students)
  const fees = useEduStore((state) => state.fees)
  const notices = useEduStore((state) => state.notices)
  const isLiveInstitutional = Boolean(token && token !== 'demo-session')
  const [searchOpen, setSearchOpen] = useState(false)

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setSearchOpen(true)
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [])

  if (!isAuthenticated || !user) return null

  const allowedHrefs = undefined
  const navigation = isLiveInstitutional
    ? getInstitutionalNavigation(user.role)
    : getWorkspaceNavigation(user.role, allowedHrefs)
  const quickActions = isLiveInstitutional ? [] : getQuickActions(user.role).filter(
    (action) => user.role === 'Super Admin' || !allowedHrefs || allowedHrefs.includes(action.href)
  )
  const canViewAllAlerts =
    user.role === 'College Admin' || user.role === 'Faculty' || user.role === 'Super Admin'
  // Browser-local fixture data is used only in the portfolio demo. Live
  // institutional accounts must never derive alerts from demo student records.
  const matchedStudent = isLiveInstitutional ? undefined : (
    students.find((student) => student.name.toLowerCase() === user.name.toLowerCase()) ?? students[0]
  )
  const scopedStudents = isLiveInstitutional ? [] : canViewAllAlerts ? students : matchedStudent ? [matchedStudent] : []
  const scopedFees = isLiveInstitutional ? [] : canViewAllAlerts ? fees : fees.filter((fee) => fee.studentId === matchedStudent?.id)
  const scopedNotices = isLiveInstitutional ? [] : (
    user.role === 'Student' || user.role === 'Parent'
      ? notices.filter((notice) => notice.target !== 'Faculty')
      : notices
  )
  const alertCount =
    scopedStudents.filter((item) => item.attendance < 75 || item.cgpa < 6).length +
    scopedFees.filter((item) => item.status === 'overdue').length +
    scopedNotices.filter((item) => item.priority === 'urgent' || item.priority === 'high').length

  const canOpenAlerts = navigation.some((item) => item.href === '/modules/alerts')

  const signOut = async () => {
    if (token && token !== 'demo-session') {
      try { await api.logout() } catch { /* Local state is cleared even if the server is unreachable. */ }
    }
    clearAuth()
    router.push('/')
  }

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 shadow-[0_1px_0_rgba(15,23,42,.04)] backdrop-blur-xl">
      <div className="flex h-16 items-center justify-between gap-3 px-4 lg:px-6">
        <Button variant="ghost" size="icon" onClick={onMenuClick} className="lg:hidden" aria-label="Open navigation">
          <Menu className="h-6 w-6" />
        </Button>

        <div className="min-w-0 flex-1">
          <CommandPalette
            trigger={
              <Button
                variant="ghost"
                size="sm"
                className="h-10 w-full max-w-md justify-start gap-2 rounded-xl border border-slate-200 bg-[#f7f8fc] text-slate-600 hover:bg-slate-100"
                onClick={() => setSearchOpen(true)}
                type="button"
              >
                <Search className="h-4 w-4 text-slate-400" />
                <span className="truncate text-sm">Search your workspace</span>
                <span className="ml-auto hidden rounded-md border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] text-slate-400 sm:inline">
                  Ctrl K
                </span>
              </Button>
            }
            isOpen={searchOpen}
            onClose={() => setSearchOpen(false)}
          >
            <CommandPalette.Section label="Available navigation">
              {navigation.slice(0, 18).map((item) => (
                <CommandPalette.Item
                  key={item.href}
                  href={item.href}
                  label={item.label}
                  description={item.description}
                  icon={<item.icon className="h-4 w-4" />}
                  onSelect={() => setSearchOpen(false)}
                />
              ))}
            </CommandPalette.Section>
            <CommandPalette.Section label="Quick actions">
              {quickActions.slice(0, 5).map((action) => (
                <CommandPalette.Item
                  key={action.href + action.label}
                  href={action.href}
                  label={action.label}
                  description={action.description}
                  icon={<action.icon className="h-4 w-4" />}
                  onSelect={() => setSearchOpen(false)}
                />
              ))}
            </CommandPalette.Section>
          </CommandPalette>
        </div>

        <div className="flex items-center gap-2">
          {canOpenAlerts && (
            <Link href="/modules/alerts">
              <Button variant="ghost" size="icon" className="relative" aria-label="Open alerts">
                <Bell className="h-5 w-5 text-slate-600" />
                {alertCount > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 min-w-4 rounded-full bg-red-500 px-1 text-center text-[10px] font-bold leading-4 text-white">
                    {alertCount > 9 ? '9+' : alertCount}
                  </span>
                )}
              </Button>
            </Link>
          )}

          <Dropdown
            trigger={
              <Button variant="ghost" className="h-10 gap-2 rounded-xl px-2">
                <Avatar name={user.name} size="sm" src={user.avatar} status="online" />
                <div className="hidden max-w-36 text-left lg:block">
                  <p className="truncate text-xs font-semibold text-slate-900">{user.name}</p>
                  <p className="truncate text-[11px] text-slate-500">{user.role}</p>
                </div>
              </Button>
            }
            content={
              <DropdownMenu label="Account">
                {!isLiveInstitutional && <>
                  <DropdownItem icon={<User className="h-4 w-4" />} onClick={() => router.push('/modules/profile')}>
                    Profile
                  </DropdownItem>
                  <DropdownItem icon={<Settings className="h-4 w-4" />} onClick={() => router.push('/modules/settings')}>
                    Settings
                  </DropdownItem>
                  <DropdownDivider />
                </>}
                <DropdownItem icon={<LogOut className="h-4 w-4" />} danger onClick={signOut}>
                  Sign out
                </DropdownItem>
              </DropdownMenu>
            }
            align="right"
          />
        </div>
      </div>
    </header>
  )
}
