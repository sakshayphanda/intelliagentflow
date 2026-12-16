import { useState } from 'react'
import { Check, ChevronRight, CircleHelp, GitFork, Layers3, Pencil, Play, Plus, Save, Trash2 } from 'lucide-react'
import type { SavedWorkflow } from '../workflow'

export type WorkspaceView = 'builder' | 'agents' | 'chat'

export function EditorHeader({ view, onNavigate }: { view: WorkspaceView; onNavigate: (view: WorkspaceView) => void }) {
  const [help, setHelp] = useState(false)
  return (
    <header className="topbar">
      <div className="brand"><span className="brand-icon"><GitFork size={19} /></span>IntelliAgentFlow</div>
      <nav className="workspace-nav" aria-label="Workspace">
        <ChevronRight size={14} aria-hidden="true" />
        <button aria-current={view === 'builder' ? 'page' : undefined} onClick={() => onNavigate('builder')}>Builder</button>
        <button aria-current={view === 'agents' ? 'page' : undefined} onClick={() => onNavigate('agents')}>Agents</button>
        <button aria-current={view === 'chat' ? 'page' : undefined} onClick={() => onNavigate('chat')}>Chat</button>
      </nav>
      <button className="icon-button help-button" title="Workflow help" aria-label="Workflow help"
        aria-expanded={help} onClick={() => setHelp(!help)}><CircleHelp size={19} /></button>
      {help && <aside className="help-popover">
        <strong>Building a workflow</strong>
        <p>Click or drag a step onto the canvas. Drag between step ports to connect them. Select a step to edit its settings.</p>
        <p>Use Delete or Backspace to remove a selected step or connection. Use Saved workflows to reopen workflows stored in this browser.</p>
      </aside>}
    </header>
  )
}

type LibraryControls = {
  workflows: SavedWorkflow[]
  selectedId: string
  busy: boolean
  error: string
  onSelect: (id: string) => void
  onCreate: () => void
  onEdit: () => void
  onDelete: () => void
}

export function WorkflowLibraryControls({ workflows, selectedId, busy, error,
  onSelect, onCreate, onEdit, onDelete }: LibraryControls) {
  return <section className="workflow-library" aria-label="Manage workflows">
    <label htmlFor="saved-workflows">Saved workflows</label>
    <select id="saved-workflows" value={selectedId} onChange={event => onSelect(event.target.value)}>
      <option value="" disabled>{workflows.length ? 'Choose a workflow' : 'No saved workflows'}</option>
      {workflows.map(workflow => <option key={workflow.id} value={workflow.id}>{workflow.name}</option>)}
    </select>
    <button className="button secondary" type="button" onClick={onEdit}
      disabled={busy || !selectedId}><Pencil size={14} /> Edit</button>
    <button className="button secondary" type="button" onClick={onDelete}
      disabled={busy || !selectedId}><Trash2 size={14} /> Delete</button>
    <button className="button secondary" type="button" onClick={onCreate}
      disabled={busy}><Plus size={15} /> New workflow</button>
    {error && <small className="error-message" role="alert">{error}</small>}
  </section>
}

type ToolbarProps = {
  name: string
  saved: boolean
  dirty: boolean
  saveError: string
  running: boolean
  waiting: boolean
  onNameChange: (name: string) => void
  onSave: () => void
  onRun: () => void
}

export function WorkflowToolbar({ name, saved, dirty, saveError, running, waiting, onNameChange, onSave, onRun }: ToolbarProps) {
  return (
    <section className="workflow-bar" aria-label="Workflow controls">
      <div className="workflow-heading">
        <span className="workflow-icon"><Layers3 size={22} strokeWidth={1.8} /></span>
        <div className="workflow-heading-text">
          <label className="eyebrow" htmlFor="workflow-name">Workflow editor</label>
          <div className="workflow-name">
            <input id="workflow-name" value={name} placeholder="Untitled workflow" maxLength={80}
              onChange={event => onNameChange(event.target.value)} />
            <label htmlFor="workflow-name" className="edit-name" title="Rename workflow"><Pencil size={13} /></label>
          </div>
        </div>
      </div>
      <div className="workflow-actions">
        <span className="save-status" role="status">
          {saveError || (dirty ? <><i />Unsaved changes</> : saved ? <><Check size={16} /> Saved</> : 'Not saved')}
        </span>
        <button className="button secondary" aria-label="Save workflow" onClick={onSave}><Save size={16} /> <span>Save</span></button>
        <button className="button primary" onClick={() => onRun()} disabled={running || waiting}>
          <Play size={15} fill="currentColor" /> <span>{running ? 'Running…' : 'Run workflow'}</span>
        </button>
      </div>
    </section>
  )
}
