import type { Metadata, Viewport } from 'next'
import { Inter } from 'next/font/google'
import './globals.css'
import { Providers } from './providers'

const inter = Inter({ subsets: ['latin'], variable: '--font-inter' })

export const metadata: Metadata = {
  title: {
    default: 'EDU_ONE | Institution Management',
    template: '%s | EDU_ONE',
  },
  description: 'EDU_ONE is an integrated college management platform for academic administration, campus operations, communication and institutional reporting.',
  keywords: ['college management', 'institution management', 'student information system', 'attendance', 'academic administration'],
  creator: 'EDU_ONE',
  manifest: '/EDU_ONE/manifest.webmanifest',
  robots: 'index, follow',
  openGraph: {
    type: 'website',
    locale: 'en_IN',
    title: 'EDU_ONE | Institution Management',
    description: 'One connected workspace for academic administration and campus operations.',
    siteName: 'EDU_ONE',
  },
  twitter: {
    card: 'summary',
    title: 'EDU_ONE | Institution Management',
    description: 'One connected workspace for academic administration and campus operations.',
  },
}

export const viewport: Viewport = {
  themeColor: '#172554',
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} antialiased`}>
      <body className="min-h-screen bg-[#f7f8fc] font-sans text-slate-900">
        <Providers>{children}</Providers>
      </body>
    </html>
  )
}
