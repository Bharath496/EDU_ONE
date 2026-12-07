import axios, { AxiosInstance, InternalAxiosRequestConfig } from 'axios'

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || (
  typeof window !== 'undefined'
    ? `${window.location.protocol}//${window.location.hostname}:8000`
    : 'http://localhost:8000'
)

class ApiClient {
  private client: AxiosInstance
  private refreshTokenPromise: Promise<string> | null = null
  private accessToken: string | null = null
  private authMode: 'institution' | 'platform' | null = null

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
      },
      timeout: 30000,
      withCredentials: true,
    })

    this.client.interceptors.request.use(
      (config: InternalAxiosRequestConfig) => {
        if (typeof window !== 'undefined') {
          if (this.accessToken) {
            config.headers.Authorization = `Bearer ${this.accessToken}`
          }
        }
        return config
      },
      (error) => Promise.reject(error)
    )

    this.client.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error.config

        if (error.response?.status === 401 && originalRequest && this.accessToken && !originalRequest._retry) {
          originalRequest._retry = true

          try {
            const newToken = await this.refreshAccessToken()
            originalRequest.headers.Authorization = `Bearer ${newToken}`
            return this.client(originalRequest)
          } catch (refreshError) {
            const destination = this.authMode === 'platform' ? '/platform/sign-in' : '/auth/sign-in'
            this.clearAuth()
            window.location.href = destination
            return Promise.reject(refreshError)
          }
        }

        return Promise.reject(error)
      }
    )
  }

  setAccessToken(token: string | null) {
    this.accessToken = token
    this.authMode = token ? 'institution' : null
  }

  private async refreshAccessToken(): Promise<string> {
    if (this.refreshTokenPromise) return this.refreshTokenPromise

    const refreshPath = this.authMode === 'platform' ? '/v1/platform/auth/refresh' : '/v1/auth/refresh'
    this.refreshTokenPromise = axios
      .post(`${API_BASE_URL}${refreshPath}`, {}, { withCredentials: true, timeout: 10000 })
      .then((response) => {
        const token = response.data.access_token as string
        this.accessToken = token
        return token
      })
      .finally(() => {
        this.refreshTokenPromise = null
      })

    return this.refreshTokenPromise
  }

  async refreshSession(): Promise<string> {
    if (!process.env.NEXT_PUBLIC_API_URL && process.env.NODE_ENV !== 'development') {
      throw new Error('Institutional API is not configured')
    }
    return this.refreshAccessToken()
  }

  async getPlatformBootstrapStatus() {
    const response = await axios.get(API_BASE_URL + '/v1/platform/bootstrap/status', { timeout: 10000 })
    return response.data as { available: boolean; owner_exists: boolean; owner_email: string }
  }

  async bootstrapPlatformOwner(data: { setup_token: string; email: string; full_name: string; password: string }) {
    const response = await axios.post(API_BASE_URL + '/v1/platform/bootstrap', data, {
      withCredentials: true,
      timeout: 15000,
    })
    return response.data
  }

  async loginPlatform(email: string, password: string) {
    const response = await axios.post(
      `${API_BASE_URL}/v1/platform/auth/login`,
      { email, password },
      { withCredentials: true, timeout: 15000 }
    )
    this.accessToken = response.data.access_token as string
    this.authMode = 'platform'
    return response.data
  }

  async refreshPlatformSession(): Promise<string> {
    const response = await axios.post(
      `${API_BASE_URL}/v1/platform/auth/refresh`,
      {},
      { withCredentials: true, timeout: 10000 }
    )
    const token = response.data.access_token as string
    this.accessToken = token
    this.authMode = 'platform'
    return token
  }

  async getPlatformMe() {
    const response = await this.client.get('/v1/platform/auth/me')
    return response.data
  }

  async logoutPlatform() {
    try {
      await axios.post(`${API_BASE_URL}/v1/platform/auth/logout`, {}, { withCredentials: true, timeout: 10000 })
    } finally {
      this.accessToken = null
      this.authMode = null
    }
  }

  async submitInstitutionApplication(data: {
    institution_name: string
    institution_type: string
    official_email: string
    official_website?: string
    official_address: string
    representative_name: string
    representative_email: string
    representative_phone: string
    affiliation_details?: string
    message?: string
  }) {
    const response = await axios.post(`${API_BASE_URL}/v1/platform/applications`, data, { timeout: 20000 })
    return response.data
  }

  async getPlatformApplications(status: 'submitted' | 'under_review' | 'info_requested' | 'approved' | 'rejected' | 'all' = 'submitted') {
    const response = await this.client.get('/v1/platform/applications', { params: { status_filter: status } })
    return response.data
  }

  async decidePlatformApplication(id: string, data: { decision: 'under_review' | 'info_requested' | 'approved' | 'rejected'; review_note?: string; institution_code?: string }) {
    const response = await this.client.post(`/v1/platform/applications/${id}/decision`, data)
    return response.data
  }

  async getPlatformInstitutions() {
    const response = await this.client.get('/v1/platform/institutions')
    return response.data
  }

  async setPlatformInstitutionStatus(id: string, data: { is_active: boolean; reason: string }) {
    const response = await this.client.post(`/v1/platform/institutions/${id}/status`, data)
    return response.data
  }

  async inviteFirstCollegeAdmin(id: string, data: { full_name: string; email: string }) {
    const response = await this.client.post(`/v1/platform/institutions/${id}/admin-invitations`, data)
    return response.data
  }

  async verifyCollegeAdminInvitation(token: string) {
    const response = await axios.post(`${API_BASE_URL}/v1/platform/invitations/verify`, { token }, { timeout: 10000 })
    return response.data
  }

  async acceptCollegeAdminInvitation(token: string, password: string) {
    const response = await axios.post(`${API_BASE_URL}/v1/platform/invitations/accept`, { token, password }, { timeout: 15000 })
    return response.data
  }

  async getPlatformAudit() {
    const response = await this.client.get('/v1/platform/audit')
    return response.data
  }

  private clearAuth() {
    this.accessToken = null
    this.authMode = null
    if (typeof window !== 'undefined') {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('user')
    }
  }

  async registerInstitutionalAccount(payload: { institution_code: string; full_name: string; email: string; password: string; requested_role: string; department_id?: string; class_id?: string; registration_number?: string; programme?: string; semester?: number; parent_student_registration_number?: string; relationship_label?: string }) {
    const response = await axios.post(`${API_BASE_URL}/v1/auth/register`, payload, { timeout: 20000 })
    return response.data
  }

  async getRegistrationOptions(institutionCode: string) {
    const response = await axios.get(`${API_BASE_URL}/v1/auth/registration-options`, { params: { institution_code: institutionCode }, timeout: 15000 })
    return response.data
  }

  async getRegistrationRequests(status: 'pending' | 'approved' | 'rejected' | 'all' = 'pending') {
    const response = await this.client.get('/v1/auth/registrations', { params: { status_filter: status } })
    return response.data
  }

  async getInstitutionalParentLinks(verified?: boolean) {
    const response = await this.client.get('/v1/parent-links', { params: verified === undefined ? undefined : { verified } })
    return response.data
  }

  async verifyInstitutionalParentLink(linkId: string) {
    const response = await this.client.post(`/v1/parent-links/${linkId}/verify`)
    return response.data
  }

  async decideRegistration(registrationId: string, decision: 'approved' | 'rejected', review_note?: string) {
    const response = await this.client.post(`/v1/auth/registrations/${registrationId}/decision`, { decision, review_note })
    return response.data
  }

  async login(institutionCode: string, email: string, password: string) {
    const response = await axios.post(
      `${API_BASE_URL}/v1/auth/login`,
      { institution_code: institutionCode, email, password },
      { withCredentials: true, timeout: 15000 }
    )
    const { access_token, user } = response.data
    this.accessToken = access_token
    this.authMode = 'institution'
    return { user, access_token }
  }

  async logout() {
    try {
      await axios.post(`${API_BASE_URL}/v1/auth/logout`, {}, { withCredentials: true, timeout: 10000 })
    } finally {
      this.clearAuth()
    }
  }

  async getCurrentUser() {
    const response = await this.client.get('/v1/auth/me')
    return response.data
  }

  async getColleges() {
    const response = await this.client.get('/colleges')
    return response.data
  }

  async getDashboardStats() {
    const response = await this.client.get('/dashboard/stats')
    return response.data
  }

  async getModules() {
    const response = await this.client.get('/modules')
    return response.data
  }

  async getCourses(params?: { department?: string; semester?: number; status?: string }) {
    const response = await this.client.get('/academics/courses', { params })
    return response.data
  }

  async createCourse(data: {
    code: string
    name: string
    credits: number
    department: string
    semester: number
    faculty_id?: string
    day: string
    start_time: string
    end_time: string
    room: string
    status: 'active' | 'inactive'
  }) {
    const response = await this.client.post('/academics/courses', data)
    return response.data
  }

  async getMessages(recipient?: string) {
    const response = await this.client.get('/communication/messages', {
      params: recipient ? { recipient } : undefined,
    })
    return response.data
  }

  async sendMessage(data: {
    sender: string
    sender_role: string
    recipient: string
    subject: string
    body: string
  }) {
    const response = await this.client.post('/communication/messages', data)
    return response.data
  }

  async markMessageRead(id: string) {
    const response = await this.client.post(`/communication/messages/${id}/read`)
    return response.data
  }

  async getSupportTickets(createdBy?: string) {
    const response = await this.client.get('/support/tickets', {
      params: createdBy ? { createdBy } : undefined,
    })
    return response.data
  }

  async createSupportTicket(data: {
    title: string
    category: string
    created_by: string
    priority: 'low' | 'medium' | 'high'
  }) {
    const response = await this.client.post('/support/tickets', data)
    return response.data
  }

  async updateSupportTicket(id: string, status: 'open' | 'in-progress' | 'resolved') {
    const response = await this.client.put(`/support/tickets/${id}`, { status })
    return response.data
  }

  async getStudents(params?: { page?: number; limit?: number; search?: string }) {
    const response = await this.client.get('/students', { params })
    return response.data
  }

  async getStudent(id: string) {
    const response = await this.client.get(`/students/${id}`)
    return response.data
  }

  async createStudent(data: any) {
    const response = await this.client.post('/students', data)
    return response.data
  }

  async updateStudent(id: string, data: any) {
    const response = await this.client.put(`/students/${id}`, data)
    return response.data
  }

  async deleteStudent(id: string) {
    const response = await this.client.delete(`/students/${id}`)
    return response.data
  }

  async getFaculty(params?: { page?: number; limit?: number; search?: string }) {
    const response = await this.client.get('/faculty', { params })
    return response.data
  }

  async getAttendance(params?: { studentId?: string; courseId?: string; date?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/attendance', { params })
    return response.data
  }

  async markAttendance(data: { studentId: string; courseId: string; date: string; status: string }) {
    const response = await this.client.post('/attendance', { student_id: data.studentId, course_id: data.courseId, date: data.date, status: data.status })
    return response.data
  }

  async bulkMarkAttendance(data: { courseId: string; date: string; records: Array<{ studentId: string; status: string }> }) {
    const response = await this.client.post('/attendance/bulk', { course_id: data.courseId, date: data.date, records: data.records.map((item) => ({ student_id: item.studentId, status: item.status })) })
    return response.data
  }

  async getExams(params?: { courseId?: string; upcoming?: boolean; page?: number; limit?: number }) {
    const response = await this.client.get('/exams', { params })
    return response.data
  }

  async getAssignments(params?: { courseId?: string; studentId?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/assignments', { params })
    return response.data
  }

  async submitAssignment(assignmentId: string, data: { content: string; attachments?: string[] }) {
    const response = await this.client.post(`/assignments/${assignmentId}/submit`, data)
    return response.data
  }

  async getFees(params?: { studentId?: string; status?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/fees', { params })
    return response.data
  }

  async makePayment(data: { feeId: string; amount: number; method: string; transactionId?: string }) {
    const response = await this.client.post('/fees/pay', { fee_id: data.feeId, amount: data.amount, method: data.method, transaction_id: data.transactionId })
    return response.data
  }

  async getNotices(params?: { role?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/notices', { params })
    return response.data
  }

  async createNotice(data: any) {
    const response = await this.client.post('/notices', data)
    return response.data
  }

  async getLibraryBooks(params?: { search?: string; category?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/library/books', { params })
    return response.data
  }

  async issueBook(bookId: string, studentId: string) {
    const response = await this.client.post('/library/issue', { book_id: bookId, student_id: studentId })
    return response.data
  }

  async returnBook(issueId: string) {
    const response = await this.client.post('/library/return', { issue_id: issueId })
    return response.data
  }

  async getReports(params?: { type: string; department?: string; semester?: number; format?: 'json' | 'csv' | 'pdf' }) {
    const response = await this.client.get('/reports', { params, responseType: params?.format === 'pdf' ? 'blob' : 'json' })
    return response.data
  }

  // Admin endpoints
  async getAdminColleges() {
    const response = await this.client.get('/admin/colleges')
    return response.data
  }

  async createCollege(data: any) {
    const response = await this.client.post('/admin/colleges', data)
    return response.data
  }

  async updateCollege(id: string, data: any) {
    const response = await this.client.put(`/admin/colleges/${id}`, data)
    return response.data
  }

  async deleteCollege(id: string) {
    const response = await this.client.delete(`/admin/colleges/${id}`)
    return response.data
  }

  async getAdminUsers(params?: { role?: string; collegeId?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/admin/users', { params })
    return response.data
  }

  async getAdminAnalytics(params?: { period?: string }) {
    const response = await this.client.get('/admin/analytics', { params })
    return response.data
  }

  async getSettings() {
    const response = await this.client.get('/settings')
    return response.data
  }

  async updateSettings(data: any) {
    const response = await this.client.put('/settings', data)
    return response.data
  }

  // Versioned database-backed institutional endpoints.
  async getInstitutionalStudents(params?: { search?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/v1/students', { params })
    return response.data
  }
  async getMyStudentProfile() {
    const response = await this.client.get('/v1/students/me')
    return response.data
  }
  async getInstitutionalCourses(params?: { department_id?: string; semester?: number; search?: string }) {
    const response = await this.client.get('/v1/academics/courses', { params })
    return response.data
  }
  async getMyAttendance() {
    const response = await this.client.get('/v1/attendance/me')
    return response.data
  }
  async getStudentAttendance(studentId: string) {
    const response = await this.client.get(`/v1/attendance/students/${studentId}`)
    return response.data
  }
  async getInstitutionalExams(params?: { course_id?: string }) {
    const response = await this.client.get('/v1/exams', { params })
    return response.data
  }
  async getMyResults() {
    const response = await this.client.get('/v1/results/me')
    return response.data
  }
  async getStudentResults(studentId: string) {
    const response = await this.client.get(`/v1/results/students/${studentId}`)
    return response.data
  }
  async getInstitutionalAssignments(params?: { course_id?: string }) {
    const response = await this.client.get('/v1/assignments', { params })
    return response.data
  }
  async getInstitutionalFees(params?: { status?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/v1/fees/invoices', { params })
    return response.data
  }

    async createInstitutionalCourse(payload: { code: string; title: string; credits: number; department_id?: string; semester: number; class_id?: string }) {
    const response = await this.client.post('/v1/academics/courses', payload)
    return response.data
  }
  async enrollStudents(courseId: string, studentProfileIds: string[]) {
    const response = await this.client.post(`/v1/academics/courses/${courseId}/enrollments`, { student_profile_ids: studentProfileIds })
    return response.data
  }
  async createAttendanceSession(payload: { course_id: string; session_date: string; period: number; topic?: string }) {
    const response = await this.client.post('/v1/attendance/sessions', payload)
    return response.data
  }
  async markInstitutionalAttendance(sessionId: string, records: Array<{ student_profile_id: string; status: 'present' | 'absent' | 'late' | 'excused'; remarks?: string }>) {
    const response = await this.client.post(`/v1/attendance/sessions/${sessionId}/records`, { records })
    return response.data
  }
  async lockAttendanceSession(sessionId: string) {
    const response = await this.client.post(`/v1/attendance/sessions/${sessionId}/lock`)
    return response.data
  }
  async createInstitutionalExam(payload: { course_id: string; code: string; title: string; exam_type: 'internal' | 'midterm' | 'final' | 'quiz' | 'practical'; start_at: string; end_at: string; max_marks: number; weight_percent?: number }) {
    const response = await this.client.post('/v1/exams', payload)
    return response.data
  }
  async publishInstitutionalExam(examId: string) {
    const response = await this.client.post(`/v1/exams/${examId}/publish`)
    return response.data
  }
  async enterExamResults(examId: string, results: Array<{ student_profile_id: string; marks_obtained: number; grade?: string; remarks?: string }>) {
    const response = await this.client.post(`/v1/exams/${examId}/results`, { results })
    return response.data
  }
  async publishExamResults(examId: string) {
    const response = await this.client.post(`/v1/exams/${examId}/publish-results`)
    return response.data
  }
  async createInstitutionalAssignment(payload: { course_id: string; title: string; description: string; due_at: string; max_marks: number }) {
    const response = await this.client.post('/v1/assignments', payload)
    return response.data
  }
  async uploadInstitutionalAssignmentFile(assignmentId: string, file: File) {
    const body = new FormData()
    body.append('file', file)
    const response = await this.client.post(`/v1/assignments/${assignmentId}/files`, body)
    return response.data
  }
  async submitInstitutionalAssignment(assignmentId: string, content: string, fileId?: string) {
    const response = await this.client.post(`/v1/assignments/${assignmentId}/submissions`, { content, file_id: fileId })
    return response.data
  }
  async getMyAssignmentSubmissions() {
    const response = await this.client.get('/v1/assignments/me/submissions')
    return response.data
  }
  async downloadAssignmentFile(assignmentId: string, fileId: string) {
    const response = await this.client.get(`/v1/assignments/${assignmentId}/files/${fileId}`, { responseType: 'blob' })
    return response.data as Blob
  }
  async gradeInstitutionalSubmission(submissionId: string, marks_obtained: number, feedback?: string) {
    const response = await this.client.post(`/v1/assignments/submissions/${submissionId}/grade`, { marks_obtained, feedback })
    return response.data
  }
  async createFeeInvoice(payload: { student_profile_id: string; invoice_number: string; fee_type: string; description?: string; amount: number; due_date: string }) {
    const response = await this.client.post('/v1/fees/invoices', payload)
    return response.data
  }
  async requestFeePayment(invoiceId: string, payload: { amount: number; method: 'upi' | 'bank_transfer' | 'cash' | 'cheque' | 'dd'; payment_reference?: string }) {
    const response = await this.client.post(`/v1/fees/invoices/${invoiceId}/payments`, payload)
    return response.data
  }
  async verifyFeePayment(paymentId: string) {
    const response = await this.client.post(`/v1/fees/payments/${paymentId}/verify`)
    return response.data
  }

  async getInstitutionalUsers(params?: { role?: string; search?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/v1/users', { params })
    return response.data
  }
  async getAuditEvents(params?: { action?: string; resource_type?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/v1/audit', { params })
    return response.data
  }
  async getStudentRiskReport(params?: { page?: number; limit?: number }) {
    const response = await this.client.get('/v1/analytics/student-risk', { params })
    return response.data
  }
  async createInstitutionalUser(payload: { email: string; full_name: string; password: string; roles: string[]; department_id?: string }) {
    const response = await this.client.post('/v1/users', payload)
    return response.data
  }
  async updateInstitutionalUserStatus(userId: string, payload: { is_active: boolean; is_locked: boolean }) {
    const response = await this.client.patch(`/v1/users/${userId}/status`, payload)
    return response.data
  }
  async createStaffAssignment(payload: { user_id: string; scope_type: 'class' | 'course'; scope_id: string; permission: string }) {
    const response = await this.client.post('/v1/staff-assignments', payload)
    return response.data
  }
  async createParentStudentLink(payload: { parent_user_id: string; student_profile_id: string; relationship_label?: string }) {
    const response = await this.client.post('/v1/parent-links', payload)
    return response.data
  }
  async verifyParentStudentLink(linkId: string) {
    const response = await this.client.post(`/v1/parent-links/${linkId}/verify`)
    return response.data
  }
  async createInstitutionalStudentProfile(payload: { user_id: string; registration_number: string; department_id?: string; programme?: string; semester?: number; class_id?: string }) {
    const response = await this.client.post('/v1/students', payload)
    return response.data
  }

  async getMyTimetable() {
    const response = await this.client.get('/v1/timetable/me')
    return response.data
  }
  async getFacultyTimetable() {
    const response = await this.client.get('/v1/timetable/faculty/me')
    return response.data
  }
  async getLinkedStudentTimetables() {
    const response = await this.client.get('/v1/timetable/linked')
    return response.data
  }
  async getInstitutionalCalendar(params?: { start_at?: string; end_at?: string }) {
    const response = await this.client.get('/v1/calendar', { params })
    return response.data
  }

  async getPlacementOpportunities(params?: { status?: string }) {
    const response = await this.client.get('/v1/placements/opportunities', { params })
    return response.data
  }
  async getMyPlacementApplications() {
    const response = await this.client.get('/v1/placements/applications/me')
    return response.data
  }
  async applyToPlacement(opportunityId: string, application_note?: string) {
    const response = await this.client.post(`/v1/placements/opportunities/${opportunityId}/apply`, { application_note })
    return response.data
  }
  async createPlacementOpportunity(payload: { company: string; title: string; description: string; location?: string; employment_type: 'full_time' | 'internship' | 'part_time' | 'contract'; eligibility_text?: string; application_deadline: string }) {
    const response = await this.client.post('/v1/placements/opportunities', payload)
    return response.data
  }
  async getOpportunityApplications(opportunityId: string) {
    const response = await this.client.get(`/v1/placements/opportunities/${opportunityId}/applications`)
    return response.data
  }
  async updatePlacementApplicationStatus(applicationId: string, status: 'shortlisted' | 'interview' | 'selected' | 'rejected') {
    const response = await this.client.patch(`/v1/placements/applications/${applicationId}/status`, { status })
    return response.data
  }

  async getCourseStudents(courseId: string) {
    const response = await this.client.get(`/v1/academics/courses/${courseId}/students`)
    return response.data
  }

  async getPendingFeePayments() {
    const response = await this.client.get('/v1/fees/payments/pending')
    return response.data
  }

  async getInstitutionalLibraryBooks(params?: { search?: string; page?: number; limit?: number }) {
    const response = await this.client.get('/v1/library/books', { params })
    return response.data
  }
  async getMyLibraryLoans() {
    const response = await this.client.get('/v1/library/loans/me')
    return response.data
  }
  async getInstitutionalLibraryLoans(params?: { student_profile_id?: string; active_only?: boolean }) {
    const response = await this.client.get('/v1/library/loans', { params })
    return response.data
  }
  async createLibraryBook(payload: { isbn: string; title: string; author: string; category?: string; publisher?: string; total_copies: number }) {
    const response = await this.client.post('/v1/library/books', payload)
    return response.data
  }
  async issueLibraryBook(payload: { book_id: string; student_profile_id: string; due_date: string }) {
    const response = await this.client.post('/v1/library/loans', payload)
    return response.data
  }
  async returnLibraryBook(loanId: string) {
    const response = await this.client.post(`/v1/library/loans/${loanId}/return`)
    return response.data
  }

  async getInstitutionalSupportTickets(params?: { status?: string }) {
    const response = await this.client.get('/v1/support/tickets', { params })
    return response.data
  }
  async getSupportTicket(ticketId: string) {
    const response = await this.client.get(`/v1/support/tickets/${ticketId}`)
    return response.data
  }
  async createInstitutionalSupportTicket(payload: { student_profile_id: string; category: string; subject: string; description: string }) {
    const response = await this.client.post('/v1/support/tickets', payload)
    return response.data
  }
  async addSupportTicketMessage(ticketId: string, body: string) {
    const response = await this.client.post(`/v1/support/tickets/${ticketId}/messages`, { body })
    return response.data
  }
  async updateInstitutionalSupportTicket(ticketId: string, payload: { status: 'open' | 'in_progress' | 'resolved' | 'closed'; assigned_to?: string; resolution?: string }) {
    const response = await this.client.patch(`/v1/support/tickets/${ticketId}`, payload)
    return response.data
  }

  async getInstitutionalAnnouncements(params?: { category?: string }) {
    const response = await this.client.get('/v1/announcements', { params })
    return response.data
  }
  async createInstitutionalAnnouncement(payload: { title: string; body: string; category: string; audience_role?: string; department_id?: string; class_id?: string }) {
    const response = await this.client.post('/v1/announcements', payload)
    return response.data
  }
  async markInstitutionalAnnouncementRead(announcementId: string) {
    const response = await this.client.post(`/v1/announcements/${announcementId}/read`)
    return response.data
  }

  async getExamResults(examId: string) {
    const response = await this.client.get(`/v1/exams/${examId}/results`)
    return response.data
  }
  async getAssignmentSubmissions(assignmentId: string) {
    const response = await this.client.get(`/v1/assignments/${assignmentId}/submissions`)
    return response.data
  }

  getClient(): AxiosInstance {
    return this.client
  }
  async getLeaveRequests() {
    const response = await this.client.get('/v1/leaves')
    return response.data
  }
  async createLeaveRequest(payload: { leave_type: 'casual' | 'sick' | 'earned' | 'on_duty' | 'other'; start_date: string; end_date: string; reason: string; student_profile_id?: string }) {
    const response = await this.client.post('/v1/leaves', payload)
    return response.data
  }
  async decideLeaveRequest(leaveId: string, status: 'approved' | 'rejected') {
    const response = await this.client.patch('/v1/leaves/' + leaveId + '/decision', { status })
    return response.data
  }

  async getMyLinkedStudents() {
    const response = await this.client.get('/v1/parent-links/me')
    return response.data
  }

  async getAcademicDepartments() {
    const response = await this.client.get('/v1/structure/departments')
    return response.data
  }
  async createAcademicDepartment(payload: { code: string; name: string }) {
    const response = await this.client.post('/v1/structure/departments', payload)
    return response.data
  }
  async getAcademicProgrammes(params?: { department_id?: string }) {
    const response = await this.client.get('/v1/structure/programmes', { params })
    return response.data
  }
  async createAcademicProgramme(payload: { department_id: string; code: string; name: string; award_level: string; duration_semesters: number }) {
    const response = await this.client.post('/v1/structure/programmes', payload)
    return response.data
  }
  async getAcademicClasses(params?: { department_id?: string; semester?: number }) {
    const response = await this.client.get('/v1/structure/classes', { params })
    return response.data
  }
  async createAcademicClass(payload: { department_id: string; programme_id?: string; code: string; name: string; academic_year: string; semester: number; section?: string; advisor_user_id?: string }) {
    const response = await this.client.post('/v1/structure/classes', payload)
    return response.data
  }

  async getMyGpa() {
    const response = await this.client.get('/v1/results/me/gpa')
    return response.data
  }
  async getStudentGpa(studentId: string) {
    const response = await this.client.get('/v1/results/students/' + studentId + '/gpa')
    return response.data
  }
  async getGradingPolicy() {
    const response = await this.client.get('/v1/grading-policy')
    return response.data
  }
  async saveGradingPolicy(payload: { name: string; bands: Array<{ grade: string; min_percentage: number; max_percentage: number; grade_points: number; is_pass: boolean }> }) {
    const response = await this.client.put('/v1/grading-policy', payload)
    return response.data
  }

  async getExamEligibilityPolicy() {
    const response = await this.client.get('/v1/exam-eligibility-policy')
    return response.data
  }
  async saveExamEligibilityPolicy(payload: { attendance_threshold_percent: number | null; require_fee_clearance: boolean; excused_counts_as_present: boolean }) {
    const response = await this.client.put('/v1/exam-eligibility-policy', payload)
    return response.data
  }
  async issueHallTickets(examId: string) {
    const response = await this.client.post('/v1/exams/' + examId + '/hall-tickets/issue')
    return response.data
  }
  async getExamHallTickets(examId: string) {
    const response = await this.client.get('/v1/exams/' + examId + '/hall-tickets')
    return response.data
  }
  async allocateExamSeats(examId: string, allocations: Array<{ hall_ticket_id: string; room: string; seat_number: string }>) {
    const response = await this.client.post('/v1/exams/' + examId + '/seating', { allocations })
    return response.data
  }
  async getMyHallTickets() {
    const response = await this.client.get('/v1/hall-tickets/me')
    return response.data
  }
  async getLinkedStudentHallTickets(studentId: string) {
    const response = await this.client.get('/v1/hall-tickets/students/' + studentId)
    return response.data
  }

  async getHrDepartments() {
    const response = await this.client.get('/v1/hr/departments')
    return response.data
  }
  async getHrStaffCandidates(query?: string) {
    const response = await this.client.get('/v1/hr/staff/candidates', { params: query ? { q: query } : {} })
    return response.data
  }
  async getHrStaff() {
    const response = await this.client.get('/v1/hr/staff')
    return response.data
  }
  async createHrStaffProfile(payload: { user_id: string; employee_code: string; department_id: string | null; designation: string; employment_type: string; joining_date: string }) {
    const response = await this.client.post('/v1/hr/staff', payload)
    return response.data
  }
  async updateHrStaffProfile(profileId: string, payload: { employee_code?: string; department_id?: string | null; designation?: string; employment_type?: string; joining_date?: string; status?: string }) {
    const response = await this.client.patch('/v1/hr/staff/' + profileId, payload)
    return response.data
  }
  async getMyStaffProfile() {
    const response = await this.client.get('/v1/hr/staff/me')
    return response.data
  }

}

export const api = new ApiClient()