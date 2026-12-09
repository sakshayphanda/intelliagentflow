import { useState } from 'react'
import { Check, ChevronRight, CircleHelp, GitFork, Layers3, Pencil, Play, Save } from 'lucide-react'

export type WorkspaceView = 'builder' | 'agents'

export function EditorHeader({ view, onNavigate }: { view: WorkspaceView; onNavigate: (view: WorkspaceView) => void }) {
  const [help, setHelp] = useState(false)
  return (
    <header className="topbar">
      <div className="brand"><span className="brand-icon"><GitFork size={19} /></span>IntelliAgentFlow</div>
      <nav className="workspace-nav" aria-label="Workspace">
        <ChevronRight size={14} aria-hidden="true" />
        <button aria-current={view === 'builder' ? 'page' : undefined} onClick={() => onNavigate('builder')}>Builder</button>
        <button aria-current={view === 'agents' ? 'page' : undefined} onClick={() => onNavigate('agents')}>Agents</button>
      </nav>
      <button className="icon-button help-button" title="Workflow help" aria-label="Workflow help"
        aria-expanded={help} onClick={() => setHelp(!help)}><CircleHelp size={19} /></button>
      {help && <aside className="help-popover">
        <strong>Building a workflow</strong>
        <p>Click or drag a step onto the canvas. Drag between step ports to connect them. Select a step to edit its settings.</p>
        <p>Use Delete or Backspace to remove a selected step or connection. Save stores your workflow in this browser.</p>
      </aside>}
    </header>
  )
}

type ToolbarProps = {
  name: string
  dirty: boolean
  saveError: string
  running: boolean
  waiting: boolean
  onNameChange: (name: string) => void
  onSave: () => void
  onRun: () => void
}

export function WorkflowToolbar({ name, dirty, saveError, running, waiting, onNameChange, onSave, onRun }: ToolbarProps) {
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
          {saveError || (dirty ? <><i />Unsaved changes</> : <><Check size={16} /> Up to date</>)}
        </span>
        <button className="button secondary" aria-label="Save workflow" onClick={onSave}><Save size={16} /> <span>Save</span></button>
        <button className="button primary" onClick={() => onRun()} disabled={running || waiting}>
          <Play size={15} fill="currentColor" /> <span>{running ? 'Running…' : 'Run workflow'}</span>
        </button>
      </div>
    </section>
  )
}
