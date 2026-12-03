import { FormEvent, useEffect, useState } from 'react'
import { BriefcaseBusiness, Building2, Check, Pencil, Plus, RefreshCw, Search, Trash2, Users, X } from 'lucide-react'
import { api, Department, DepartmentInput, Employee, EmployeeInput } from './api'

type Section = 'employees' | 'departments'
type EditorState = { kind: 'employee'; value?: Employee } | { kind: 'department'; value?: Department } | null

const emptyDepartment: DepartmentInput = { name: '', description: '' }
const emptyEmployee: EmployeeInput = { name: '', email: '', job_title: '', department_id: 0 }

function initials(name: string) {
  return name.split(/\s+/).map((part) => part[0]).slice(0, 2).join('').toUpperCase()
}

export default function App() {
  const [section, setSection] = useState<Section>('employees')
  const [employees, setEmployees] = useState<Employee[]>([])
  const [departments, setDepartments] = useState<Department[]>([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [editor, setEditor] = useState<EditorState>(null)

  async function loadData() {
    setLoading(true)
    setError('')
    try {
      const [nextEmployees, nextDepartments] = await Promise.all([api.employees(), api.departments()])
      setEmployees(nextEmployees)
      setDepartments(nextDepartments)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to reach the gateway')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadData()
  }, [])

  const departmentNames = new Map(departments.map((department) => [department.id, department.name]))
  const normalizedSearch = search.trim().toLowerCase()
  const visibleEmployees = employees.filter((employee) =>
    [employee.name, employee.email, employee.job_title, departmentNames.get(employee.department_id) ?? '']
      .some((value) => value.toLowerCase().includes(normalizedSearch)),
  )
  const visibleDepartments = departments.filter((department) =>
    [department.name, department.description ?? ''].some((value) => value.toLowerCase().includes(normalizedSearch)),
  )

  async function remove(sectionName: Section, id: number) {
    const label = sectionName === 'employees' ? 'employee' : 'department'
    if (!window.confirm(`Delete this ${label}?`)) return
    setSaving(true)
    setError('')
    try {
      await (sectionName === 'employees' ? api.deleteEmployee(id) : api.deleteDepartment(id))
      await loadData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : `Unable to delete ${label}`)
    } finally {
      setSaving(false)
    }
  }

  async function save(event: FormEvent, data: EmployeeInput | DepartmentInput) {
    event.preventDefault()
    if (!editor) return
    setSaving(true)
    setError('')
    try {
      if (editor.kind === 'employee') {
        const input = data as EmployeeInput
        await (editor.value ? api.updateEmployee(editor.value.id, input) : api.createEmployee(input))
      } else {
        const input = data as DepartmentInput
        await (editor.value ? api.updateDepartment(editor.value.id, input) : api.createDepartment(input))
      }
      setEditor(null)
      await loadData()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to save changes')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark"><Check size={17} strokeWidth={3} /></span> PeopleOps</div>
        <nav aria-label="Primary navigation">
          <button className={section === 'employees' ? 'active' : ''} onClick={() => { setSection('employees'); setSearch('') }}>
            <Users size={18} /> Employees <span>{employees.length}</span>
          </button>
          <button className={section === 'departments' ? 'active' : ''} onClick={() => { setSection('departments'); setSearch('') }}>
            <Building2 size={18} /> Departments <span>{departments.length}</span>
          </button>
        </nav>
        <div className="gateway-status"><i /> Gateway connected</div>
      </aside>

      <main>
        <header className="topbar">
          <div className="workspace-label">People directory</div>
          <button className="icon-button" title="Refresh data" aria-label="Refresh data" onClick={() => void loadData()} disabled={loading}>
            <RefreshCw size={18} className={loading ? 'spin' : ''} />
          </button>
        </header>

        <section className="content">
          <div className="page-heading">
            <div><p className="eyebrow">Workspace</p><h1>{section === 'employees' ? 'Employees' : 'Departments'}</h1></div>
            <button className="primary-button" onClick={() => setEditor(section === 'employees' ? { kind: 'employee' } : { kind: 'department' })}>
              <Plus size={18} /> Add {section === 'employees' ? 'employee' : 'department'}
            </button>
          </div>

          <div className="metrics">
            <Metric icon={<Users size={19} />} label="Total employees" value={employees.length} />
            <Metric icon={<Building2 size={19} />} label="Departments" value={departments.length} />
            <Metric icon={<BriefcaseBusiness size={19} />} label="Average team size" value={departments.length ? (employees.length / departments.length).toFixed(1) : '0'} />
          </div>

          <div className="table-toolbar">
            <div><h2>{section === 'employees' ? 'Team directory' : 'Organization units'}</h2><p>{section === 'employees' ? 'Search people, roles, and teams' : 'Manage department records'}</p></div>
            <label className="search"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search..." aria-label="Search" /></label>
          </div>

          {error && <div className="alert" role="alert"><span>{error}</span><button className="icon-button" aria-label="Dismiss error" onClick={() => setError('')}><X size={17} /></button></div>}

          <div className="table-panel">
            {loading ? <div className="empty-state"><RefreshCw size={24} className="spin" /><p>Loading workspace...</p></div> : section === 'employees' ? (
              visibleEmployees.length ? <table><thead><tr><th>Employee</th><th>Role</th><th>Department</th><th className="actions-column">Actions</th></tr></thead><tbody>{visibleEmployees.map((employee) => <tr key={employee.id}>
                <td><div className="identity"><span className="avatar">{initials(employee.name)}</span><div><strong>{employee.name}</strong><small>{employee.email}</small></div></div></td>
                <td>{employee.job_title}</td><td><span className="department-pill">{departmentNames.get(employee.department_id) ?? `Department ${employee.department_id}`}</span></td>
                <td><Actions onEdit={() => setEditor({ kind: 'employee', value: employee })} onDelete={() => void remove('employees', employee.id)} disabled={saving} /></td>
              </tr>)}</tbody></table> : <Empty section={section} search={search} onAdd={() => setEditor({ kind: 'employee' })} />
            ) : visibleDepartments.length ? <table><thead><tr><th>Department</th><th>Description</th><th>Team members</th><th className="actions-column">Actions</th></tr></thead><tbody>{visibleDepartments.map((department) => <tr key={department.id}>
              <td><div className="identity"><span className="avatar department"><Building2 size={18} /></span><strong>{department.name}</strong></div></td><td>{department.description || 'No description'}</td><td>{employees.filter((employee) => employee.department_id === department.id).length}</td>
              <td><Actions onEdit={() => setEditor({ kind: 'department', value: department })} onDelete={() => void remove('departments', department.id)} disabled={saving} /></td>
            </tr>)}</tbody></table> : <Empty section={section} search={search} onAdd={() => setEditor({ kind: 'department' })} />}
          </div>
        </section>
      </main>

      {editor && <Editor key={`${editor.kind}-${editor.value?.id ?? 'new'}`} editor={editor} saving={saving} departments={departments} onClose={() => setEditor(null)} onSave={save} />}
    </div>
  )
}

function Metric({ icon, label, value }: { icon: React.ReactNode; label: string; value: React.ReactNode }) {
  return <div className="metric"><span className="metric-icon">{icon}</span><div><p>{label}</p><strong>{value}</strong></div></div>
}

function Actions({ onEdit, onDelete, disabled }: { onEdit: () => void; onDelete: () => void; disabled: boolean }) {
  return <div className="row-actions"><button className="icon-button" title="Edit" aria-label="Edit" onClick={onEdit} disabled={disabled}><Pencil size={16} /></button><button className="icon-button danger" title="Delete" aria-label="Delete" onClick={onDelete} disabled={disabled}><Trash2 size={16} /></button></div>
}

function Empty({ section, search, onAdd }: { section: Section; search: string; onAdd: () => void }) {
  return <div className="empty-state"><Building2 size={25} /><h3>No {section} found</h3><p>{search ? 'Try a different search.' : `Add the first ${section === 'employees' ? 'employee' : 'department'} to get started.`}</p>{!search && <button className="secondary-button" onClick={onAdd}><Plus size={17} /> Add record</button>}</div>
}

function Editor({ editor, saving, departments, onClose, onSave }: { editor: Exclude<EditorState, null>; saving: boolean; departments: Department[]; onClose: () => void; onSave: (event: FormEvent, data: EmployeeInput | DepartmentInput) => Promise<void> }) {
  const [employee, setEmployee] = useState<EmployeeInput>(editor.kind === 'employee' && editor.value ? {
    name: editor.value.name,
    email: editor.value.email,
    job_title: editor.value.job_title,
    department_id: editor.value.department_id,
  } : emptyEmployee)
  const [department, setDepartment] = useState<DepartmentInput>(editor.kind === 'department' && editor.value ? { name: editor.value.name, description: editor.value.description ?? '' } : emptyDepartment)
  const isEmployee = editor.kind === 'employee'

  return <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><section className="modal" role="dialog" aria-modal="true" aria-labelledby="editor-title">
    <header><div><p className="eyebrow">{editor.value ? 'Update record' : 'New record'}</p><h2 id="editor-title">{editor.value ? 'Edit' : 'Add'} {editor.kind}</h2></div><button className="icon-button" aria-label="Close" onClick={onClose}><X size={19} /></button></header>
    <form onSubmit={(event) => void onSave(event, isEmployee ? employee : department)}>
      {isEmployee ? <>
        <Field label="Full name"><input required minLength={1} maxLength={100} value={employee.name} onChange={(event) => setEmployee({ ...employee, name: event.target.value })} autoFocus /></Field>
        <Field label="Email address"><input required type="email" value={employee.email} onChange={(event) => setEmployee({ ...employee, email: event.target.value })} /></Field>
        <Field label="Job title"><input required minLength={1} maxLength={100} value={employee.job_title} onChange={(event) => setEmployee({ ...employee, job_title: event.target.value })} /></Field>
        <Field label="Department"><select required value={employee.department_id} onChange={(event) => setEmployee({ ...employee, department_id: Number(event.target.value) })}><option value="0" disabled>Select a department</option>{departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></Field>
        {!departments.length && <p className="form-note">Create a department before adding an employee.</p>}
      </> : <>
        <Field label="Department name"><input required minLength={1} maxLength={100} value={department.name} onChange={(event) => setDepartment({ ...department, name: event.target.value })} autoFocus /></Field>
        <Field label="Description"><textarea rows={4} value={department.description ?? ''} onChange={(event) => setDepartment({ ...department, description: event.target.value })} /></Field>
      </>}
      <footer><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button type="submit" className="primary-button" disabled={saving || (isEmployee && (!departments.length || employee.department_id === 0))}>{saving ? 'Saving...' : 'Save changes'}</button></footer>
    </form>
  </section></div>
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>
}
