export type Department = {
  id: number
  name: string
  description: string | null
}

export type Employee = {
  id: number
  name: string
  email: string
  job_title: string
  department_id: number
}

export type DepartmentInput = Omit<Department, 'id'>
export type EmployeeInput = Omit<Employee, 'id'>

type ApiErrorBody = { detail?: string | Array<{ msg: string }> }

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: options.body ? { 'Content-Type': 'application/json', ...options.headers } : options.headers,
  })

  if (!response.ok) {
    const error = (await response.json().catch(() => ({}))) as ApiErrorBody
    const detail = Array.isArray(error.detail)
      ? error.detail.map((item) => item.msg).join(', ')
      : error.detail
    throw new Error(detail || `Gateway request failed with HTTP ${response.status}`)
  }

  return response.status === 204 ? (undefined as T) : response.json()
}

export const api = {
  departments: () => request<Department[]>('/departments'),
  createDepartment: (body: DepartmentInput) => request<Department>('/departments', { method: 'POST', body: JSON.stringify(body) }),
  updateDepartment: (id: number, body: DepartmentInput) => request<Department>(`/departments/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteDepartment: (id: number) => request<void>(`/departments/${id}`, { method: 'DELETE' }),
  employees: () => request<Employee[]>('/employees'),
  createEmployee: (body: EmployeeInput) => request<Employee>('/employees', { method: 'POST', body: JSON.stringify(body) }),
  updateEmployee: (id: number, body: EmployeeInput) => request<Employee>(`/employees/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteEmployee: (id: number) => request<void>(`/employees/${id}`, { method: 'DELETE' }),
}
