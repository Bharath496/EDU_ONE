import type { NavItem, QuickAction } from './types'
import {
  LayoutDashboard,
  GraduationCap,
  UserCheck,
  CalendarCheck,
  ClipboardList,
  FilePen,
  Library,
  IndianRupee,
  Megaphone,
  FileText,
  Settings,
  Shield,
  Building2,
  Users,
  CreditCard,
  BarChart3,
  BookOpen,
  Award,
  Bell,
  Plus,
  User,
  MessageSquare,
  CircleHelp,
  BookMarked,
  KeyRound,
} from 'lucide-react'

export const GLOBAL_NAV: NavItem[] = [
  { label: 'Dashboard', href: '/dashboard', icon: LayoutDashboard, description: 'Overview and current priorities' },
  { label: 'Academics', href: '/modules/academics', icon: BookMarked, description: 'Courses, subjects, timetable and faculty' },
  { label: 'Students', href: '/modules/students', icon: GraduationCap, description: 'Student records and academic profile data' },
  { label: 'Faculty', href: '/modules/faculty', icon: UserCheck, description: 'Faculty directory and teaching staff' },
  { label: 'My Classes', href: '/modules/my-classes', icon: BookOpen, description: 'Weekly class schedule' },
  { label: 'Attendance', href: '/modules/attendance', icon: CalendarCheck, description: 'Attendance sessions and history' },
  { label: 'Exams', href: '/modules/exams', icon: ClipboardList, description: 'Exam schedules and assessment workflows' },
  { label: 'Assignments', href: '/modules/assignments', icon: FilePen, description: 'Coursework and submission progress' },
  { label: 'Marks', href: '/modules/marks', icon: Award, description: 'Marks, grades and pass status' },
  { label: 'Library', href: '/modules/library', icon: Library, description: 'Catalog and inventory workflows' },
  { label: 'Fees', href: '/modules/fees', icon: IndianRupee, description: 'Fee ledger and payment status' },
  { label: 'Communication', href: '/modules/communication', icon: MessageSquare, description: 'Messages, announcements and contacts' },
  { label: 'Notices', href: '/modules/notices', icon: Megaphone, description: 'Announcements and notice publishing' },
  { label: 'Alerts', href: '/modules/alerts', icon: Bell, description: 'Cross-module alerts and reminders' },
  { label: 'Reports', href: '/modules/reports', icon: FileText, description: 'CSV exports and summaries' },
  { label: 'Student Intelligence', href: '/modules/student-intelligence', icon: BarChart3, description: 'Explainable academic-risk monitoring' },
  { label: 'Help & Support', href: '/modules/help', icon: CircleHelp, description: 'FAQs and support tickets' },
  { label: 'Profile', href: '/modules/profile', icon: User, description: 'Demo account profile' },
  { label: 'Settings', href: '/modules/settings', icon: Settings, description: 'Preferences, backup and restore' },
]

export const ADMIN_NAV: NavItem[] = [
  { label: 'Admin Console', href: '/admin', icon: Shield, description: 'Platform demo overview' },
  { label: 'Institutions', href: '/admin/colleges', icon: Building2, description: 'Manage fictional demo tenants' },
  { label: 'Platform Users', href: '/admin/users', icon: Users, description: 'Manage demo platform users' },
  { label: 'Roles & Permissions', href: '/admin/roles', icon: KeyRound, description: 'Configure module access by institution role' },
  { label: 'Plans', href: '/admin/billing', icon: CreditCard, description: 'Illustrative plan ledger' },
  { label: 'Platform Analytics', href: '/admin/analytics', icon: BarChart3, description: 'Demo tenant and user analytics' },
  { label: 'Platform Settings', href: '/admin/settings', icon: Settings, description: 'Local platform-demo controls' },
]

const byHref = (hrefs: string[]) => GLOBAL_NAV.filter((item) => hrefs.includes(item.href))

const DEFAULT_ROLE_NAV: Record<string, string[]> = {
  'College Admin': GLOBAL_NAV.map((item) => item.href),
  Faculty: [
    '/dashboard',
    '/modules/academics',
    '/modules/my-classes',
    '/modules/students',
    '/modules/attendance',
    '/modules/exams',
    '/modules/assignments',
    '/modules/marks',
    '/modules/library',
    '/modules/communication',
    '/modules/notices',
    '/modules/alerts',
    '/modules/reports',
    '/modules/student-intelligence',
    '/modules/help',
    '/modules/profile',
    '/modules/settings',
  ],
  Student: [
    '/dashboard',
    '/modules/academics',
    '/modules/attendance',
    '/modules/exams',
    '/modules/assignments',
    '/modules/marks',
    '/modules/library',
    '/modules/fees',
    '/modules/communication',
    '/modules/notices',
    '/modules/alerts',
    '/modules/help',
    '/modules/profile',
    '/modules/settings',
  ],
  Parent: [
    '/dashboard',
    '/modules/academics',
    '/modules/attendance',
    '/modules/marks',
    '/modules/fees',
    '/modules/communication',
    '/modules/notices',
    '/modules/alerts',
    '/modules/help',
    '/modules/profile',
    '/modules/settings',
  ],
  Staff: [
    '/dashboard',
    '/modules/academics',
    '/modules/students',
    '/modules/attendance',
    '/modules/library',
    '/modules/fees',
    '/modules/communication',
    '/modules/notices',
    '/modules/alerts',
    '/modules/help',
    '/modules/profile',
    '/modules/settings',
  ],
}



// Navigation for database-backed institutional users. These destinations use
// the authenticated /v1 API; the /modules/* pages remain portfolio-demo pages.
const INSTITUTIONAL_NAV_ITEMS: NavItem[] = [
  { label: 'Overview', href: '/institutional', icon: LayoutDashboard, description: 'Institution workspace and current priorities' },
  { label: 'Academic operations', href: '/institutional/academics', icon: BookMarked, description: 'Courses, exams, assignments and results' },
  { label: 'Academic structure', href: '/institutional/structure', icon: Building2, description: 'Departments, programmes and classes' },
  { label: 'User management', href: '/institutional/users', icon: Users, description: 'Institution accounts and scoped role assignments' },
  { label: 'Registration approvals', href: '/institutional/registrations', icon: Shield, description: 'Review student, parent and staff access requests' },
  { label: 'Attendance', href: '/institutional/attendance', icon: CalendarCheck, description: 'Course attendance sessions and registers' },
  { label: 'Timetable & calendar', href: '/institutional/timetable', icon: CalendarCheck, description: 'Institution calendar and personal timetable' },
  { label: 'Grading policy', href: '/institutional/grading', icon: Award, description: 'Official grade bands and GPA policy' },
  { label: 'Hall tickets', href: '/institutional/hall-tickets', icon: ClipboardList, description: 'Exam eligibility, hall tickets and seating' },
  { label: 'Finance', href: '/institutional/finance', icon: IndianRupee, description: 'Invoices and payment verification' },
  { label: 'Library', href: '/institutional/library', icon: Library, description: 'Catalogue, loans and circulation' },
  { label: 'Placements', href: '/institutional/placements', icon: GraduationCap, description: 'Opportunities and student applications' },
  { label: 'HR & staff', href: '/institutional/hr', icon: UserCheck, description: 'Staff profiles and HR operations' },
  { label: 'Leave requests', href: '/institutional/leaves', icon: FileText, description: 'Submit and review leave requests' },
  { label: 'Announcements', href: '/institutional/announcements', icon: Megaphone, description: 'Institution notices and read receipts' },
  { label: 'Support', href: '/institutional/support', icon: CircleHelp, description: 'Student and institution support tickets' },
  { label: 'Audit history', href: '/institutional/audit', icon: FileText, description: 'Institution-scoped administrative audit trail' },
  { label: 'Student analytics', href: '/institutional/analytics', icon: BarChart3, description: 'Explainable academic support signals' },
]

const INSTITUTIONAL_ROLE_HREFS: Record<string, string[]> = {
  'College Admin': INSTITUTIONAL_NAV_ITEMS.map(item => item.href),
  Principal: ['/institutional', '/institutional/academics', '/institutional/analytics', '/institutional/leaves', '/institutional/announcements', '/institutional/support', '/institutional/timetable', '/institutional/hall-tickets'],
  'Vice Principal': ['/institutional', '/institutional/academics', '/institutional/analytics', '/institutional/leaves', '/institutional/announcements', '/institutional/support', '/institutional/timetable', '/institutional/hall-tickets'],
  HOD: ['/institutional', '/institutional/academics', '/institutional/structure', '/institutional/attendance', '/institutional/analytics', '/institutional/leaves', '/institutional/announcements', '/institutional/timetable'],
  'Class Advisor': ['/institutional', '/institutional/academics', '/institutional/attendance', '/institutional/analytics', '/institutional/leaves', '/institutional/announcements', '/institutional/timetable'],
  Faculty: ['/institutional', '/institutional/academics', '/institutional/attendance', '/institutional/timetable', '/institutional/leaves', '/institutional/announcements'],
  Student: ['/institutional', '/institutional/academics', '/institutional/timetable', '/institutional/hall-tickets', '/institutional/library', '/institutional/support', '/institutional/leaves', '/institutional/announcements'],
  Parent: ['/institutional', '/institutional/academics', '/institutional/timetable', '/institutional/hall-tickets', '/institutional/support', '/institutional/leaves', '/institutional/announcements'],
  'Exam Cell': ['/institutional', '/institutional/academics', '/institutional/hall-tickets', '/institutional/leaves', '/institutional/announcements'],
  Accounts: ['/institutional', '/institutional/finance', '/institutional/leaves', '/institutional/announcements'],
  Librarian: ['/institutional', '/institutional/library', '/institutional/leaves', '/institutional/announcements'],
  'Placement Officer': ['/institutional', '/institutional/placements', '/institutional/analytics', '/institutional/leaves', '/institutional/announcements'],
  HR: ['/institutional', '/institutional/hr', '/institutional/leaves', '/institutional/announcements'],
  Admissions: ['/institutional', '/institutional/analytics', '/institutional/leaves', '/institutional/announcements'],
  'Support Staff': ['/institutional', '/institutional/support', '/institutional/leaves', '/institutional/announcements'],
  Staff: ['/institutional', '/institutional/leaves', '/institutional/announcements'],
}

export function getInstitutionalNavigation(role: string): NavItem[] {
  const allowed = new Set(INSTITUTIONAL_ROLE_HREFS[role] ?? ['/institutional'])
  return INSTITUTIONAL_NAV_ITEMS.filter(item => allowed.has(item.href))
}

export function getWorkspaceNavigation(role: string, allowedHrefs?: string[]): NavItem[] {
  if (role === 'Super Admin') {
    return [...ADMIN_NAV, ...byHref(['/dashboard', '/modules/alerts', '/modules/reports', '/modules/help', '/modules/profile', '/modules/settings'])]
  }

  const hrefs = allowedHrefs?.length ? allowedHrefs : (DEFAULT_ROLE_NAV[role] ?? ['/dashboard', '/modules/profile', '/modules/settings'])
  return byHref(hrefs)
}

export function getQuickActions(role: string): QuickAction[] {
  const actions: Record<string, QuickAction[]> = {
    'Super Admin': [
      { label: 'Add Institution', href: '/admin/colleges', icon: Plus, description: 'Open the functional tenant manager' },
      { label: 'Platform Users', href: '/admin/users', icon: Users, description: 'Manage demo users' },
      { label: 'Roles & Permissions', href: '/admin/roles', icon: KeyRound, description: 'Configure module access' },
      { label: 'Platform Analytics', href: '/admin/analytics', icon: BarChart3, description: 'Inspect demo platform metrics' },
    ],
    'College Admin': [
      { label: 'Open Students', href: '/modules/students', icon: GraduationCap, description: 'Manage student records' },
      { label: 'Academic Setup', href: '/modules/academics', icon: BookMarked, description: 'Manage course catalog' },
      { label: 'Publish Notice', href: '/modules/notices', icon: Megaphone, description: 'Open announcement publisher' },
      { label: 'Run Reports', href: '/modules/reports', icon: FileText, description: 'Export current workspace data' },
    ],
    Faculty: [
      { label: 'My Classes', href: '/modules/my-classes', icon: BookOpen, description: 'View class schedule' },
      { label: 'Mark Attendance', href: '/modules/attendance', icon: CalendarCheck, description: 'Open attendance workspace' },
      { label: 'Create Assignment', href: '/modules/assignments', icon: FilePen, description: 'Open assignment creator' },
      { label: 'Enter Marks', href: '/modules/marks', icon: Award, description: 'Edit marks and grades' },
    ],
    Student: [
      { label: 'Academics', href: '/modules/academics', icon: BookMarked, description: 'View courses and timetable' },
      { label: 'View Attendance', href: '/modules/attendance', icon: CalendarCheck, description: 'Check attendance data' },
      { label: 'Assignments', href: '/modules/assignments', icon: FilePen, description: 'Review coursework' },
      { label: 'Fee Status', href: '/modules/fees', icon: IndianRupee, description: 'View dues and payments' },
    ],
    Parent: [
      { label: 'Child Progress', href: '/dashboard', icon: LayoutDashboard, description: 'View overview' },
      { label: 'Track Attendance', href: '/modules/attendance', icon: CalendarCheck, description: 'Monitor attendance' },
      { label: 'Fee Status', href: '/modules/fees', icon: IndianRupee, description: 'Check dues' },
      { label: 'Alerts', href: '/modules/alerts', icon: Bell, description: 'View current alerts' },
    ],
    Staff: [
      { label: 'Student Lookup', href: '/modules/students', icon: GraduationCap, description: 'Open read-only student records' },
      { label: 'Library', href: '/modules/library', icon: Library, description: 'Manage library inventory' },
      { label: 'Fee Desk', href: '/modules/fees', icon: IndianRupee, description: 'Review fee records' },
      { label: 'Support', href: '/modules/help', icon: CircleHelp, description: 'Manage support tickets' },
    ],
  }
  return actions[role] || actions.Student
}

export function getMobileNavigation(role: string, allowedHrefs?: string[]): NavItem[] {
  const navigation = getWorkspaceNavigation(role, allowedHrefs)
  const preferred: Record<string, string[]> = {
    'Super Admin': ['/admin', '/admin/colleges', '/admin/users', '/admin/analytics', '/modules/profile'],
    'College Admin': ['/dashboard', '/modules/academics', '/modules/students', '/modules/alerts', '/modules/profile'],
    Faculty: ['/dashboard', '/modules/my-classes', '/modules/attendance', '/modules/marks', '/modules/profile'],
    Student: ['/dashboard', '/modules/academics', '/modules/assignments', '/modules/alerts', '/modules/profile'],
    Parent: ['/dashboard', '/modules/attendance', '/modules/fees', '/modules/alerts', '/modules/profile'],
    Staff: ['/dashboard', '/modules/students', '/modules/library', '/modules/help', '/modules/profile'],
  }
  const wanted = preferred[role] ?? ['/dashboard', '/modules/profile']
  return wanted.map((href) => navigation.find((item) => item.href === href)).filter(Boolean) as NavItem[]
}

export const GLOBAL_ELEMENTS = [
  'Command palette (Ctrl/Cmd+K)',
  'Live alerts',
  'User profile menu',
  'Role-aware navigation',
  'Role-based quick actions',
  'Persistent local demo data',
]
