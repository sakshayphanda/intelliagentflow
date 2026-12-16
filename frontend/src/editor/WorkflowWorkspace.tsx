import { useState } from 'react'
import type { XYPosition } from '@xyflow/react'
import { WorkflowLibraryControls, WorkflowToolbar } from './EditorHeader'
import type { Agent } from '../agents/agents'
import { NodeInspector } from './NodeInspector'
import { NodeLibrary } from './NodeLibrary'
import { RunPanel } from './RunPanel'
import { WorkflowCanvas, type MobilePanel } from './WorkflowCanvas'
import { useWorkflowEditor } from './useWorkflowEditor'
import { useWorkflowRun } from './useWorkflowRun'
import { blankWorkflow, loadWorkflowLibrary, saveWorkflowLibrary, starter,
  type SavedWorkflow, type StepKind, type Workflow, type WorkflowLibrary } from '../workflow'

type Props = { active: boolean; agents: Agent[]; onManageAgents: () => void }

export function WorkflowWorkspace({ active, agents, onManageAgents }: Props) {
  const [library, setLibrary] = useState(loadWorkflowLibrary)
  const [draft, setDraft] = useState(() => library.workflows.find(workflow => workflow.id === library.activeId)
    ?? library.workflows[0] ?? (library.activeId ? blankWorkflow() : { ...starter, id: blankWorkflow().id }))

  function persist(updated: WorkflowLibrary) {
    saveWorkflowLibrary(updated)
    setLibrary(updated)
  }

  function save(workflow: Workflow) {
    const saved = { ...workflow, id: draft.id }
    const workflows = library.workflows.some(item => item.id === draft.id)
      ? library.workflows.map(item => item.id === draft.id ? saved : item)
      : [...library.workflows, saved]
    persist({ workflows, activeId: draft.id })
  }

  function remove(id: string) {
    const workflows = library.workflows.filter(workflow => workflow.id !== id)
    const next = workflows[0] ?? blankWorkflow()
    persist({ workflows, activeId: library.activeId === id ? next.id : library.activeId })
    if (draft.id === id) setDraft(next)
  }

  return <WorkflowEditor key={draft.id} active={active} agents={agents} onManageAgents={onManageAgents}
    draft={draft} saved={library.workflows} onOpen={setDraft} onSave={save} onDelete={remove} />
}

type EditorProps = Props & {
  draft: SavedWorkflow
  saved: SavedWorkflow[]
  onOpen: (workflow: SavedWorkflow) => void
  onSave: (workflow: Workflow) => void
  onDelete: (id: string) => void
}

function WorkflowEditor({ active, agents, onManageAgents, draft, saved, onOpen, onSave, onDelete }: EditorProps) {
  const [mobilePanel, setMobilePanel] = useState<MobilePanel | null>(null)
  const [selection, setSelection] = useState<string | null>(null)
  const [libraryError, setLibraryError] = useState('')
  const editor = useWorkflowEditor(draft, onSave)
  const { name, nodes, edges } = editor.workflow
  const run = useWorkflowRun(editor.workflow, agents)
  const selected = saved.find(workflow => workflow.id === (selection ?? draft.id))
  const leaveWarning = [editor.dirty && 'Unsaved changes will be lost.', run.waiting && 'The pending review will be closed.']
    .filter(Boolean).join(' ')

  function open(workflow: SavedWorkflow) {
    if (!leaveWarning || window.confirm(`${leaveWarning} Continue?`)) onOpen(workflow)
  }

  function edit() {
    if (selected?.id === draft.id) document.getElementById('workflow-name')?.focus()
    else if (selected) open(selected)
  }

  function remove() {
    if (!selected) return
    const warning = selected.id === draft.id && leaveWarning ? ` ${leaveWarning}` : ''
    if (!window.confirm(`Delete “${selected.name}”?${warning}`)) return
    try {
      onDelete(selected.id)
      setSelection(null)
      setLibraryError('')
    } catch {
      setLibraryError('Could not delete the workflow from browser storage.')
    }
  }

  function insert(kind: StepKind, position?: XYPosition) {
    editor.insert(kind, position)
    setMobilePanel(null)
  }

  function togglePanel(panel: MobilePanel) {
    setMobilePanel(current => current === panel ? null : panel)
  }

  if (!active) return null

  return (
    <>
      <WorkflowLibraryControls workflows={saved} selectedId={selected?.id ?? ''}
        busy={run.running} error={libraryError} onSelect={setSelection}
        onCreate={() => open(blankWorkflow())} onEdit={edit} onDelete={remove} />
      <WorkflowToolbar name={name} saved={saved.some(workflow => workflow.id === draft.id)}
        dirty={editor.dirty} saveError={editor.saveError}
        running={run.running} waiting={Boolean(run.waiting)}
        onNameChange={editor.setName} onSave={editor.save} onRun={run.run} />

      <div className="workspace">
        <NodeLibrary open={mobilePanel === 'library'}
          hasInput={nodes.some(node => node.data.kind === 'input')}
          hasInvoiceExtractor={nodes.some(node => node.data.kind === 'invoice_extract')} onInsert={insert} />
        <main className="center">
          <WorkflowCanvas canvasRef={editor.canvasRef} nodes={nodes} edges={edges}
            onNodesChange={editor.onNodesChange} onEdgesChange={editor.onEdgesChange}
            onConnect={editor.connect} canConnect={editor.canConnect} onInsert={insert} onTogglePanel={togglePanel} />
          <RunPanel open={run.open} running={run.running} result={run.result} waiting={run.waiting}
            error={run.error} onToggle={run.toggle} onReview={run.run} />
        </main>
        <NodeInspector open={mobilePanel === 'inspector'} node={editor.selected} agents={agents} onManageAgents={onManageAgents}
          onUpdate={editor.updateStep} onDelete={editor.deleteStep} />
      </div>

      <footer className="status-bar">
        <span><i /> Local workspace</span>
        <span>{nodes.length} {nodes.length === 1 ? 'node' : 'nodes'} <b>·</b> {edges.length} {edges.length === 1 ? 'connection' : 'connections'}</span>
      </footer>
    </>
  )
}
