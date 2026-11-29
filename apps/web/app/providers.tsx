'use client'

import { ReactNode, useEffect } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { useAuthStore } from '@/lib/auth-store'
import { PwaRegister } from '@/components/PwaRegister'

export function Providers({ children }: { children: ReactNode }) {
  const hydrate = useAuthStore((state) => state.hydrate)
  const { token, isAuthenticated, isLoading } = useAuthStore()
  const pathname = usePathname()
  const router = useRouter()

  useEffect(() => {
    void hydrate()
  }, [hydrate])

  useEffect(() => {
    if (isLoading || !isAuthenticated || !token) return
    const isDemoRoute = pathname === '/dashboard' || pathname.startsWith('/modules/') || pathname.startsWith('/admin/')
    const isInstitutionalRoute = pathname === '/institutional' || pathname.startsWith('/institutional/')
    if (token !== 'demo-session' && isDemoRoute) router.replace('/institutional')
    if (token === 'demo-session' && isInstitutionalRoute) router.replace('/dashboard')
  }, [isAuthenticated, isLoading, pathname, router, token])

  return <><PwaRegister />{children}</>
}
