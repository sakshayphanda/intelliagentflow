import { useState } from 'react'
import type { XYPosition } from '@xyflow/react'
import { WorkflowToolbar } from './EditorHeader'
import type { Agent } from '../agents/agents'
import { NodeInspector } from './NodeInspector'
import { NodeLibrary } from './NodeLibrary'
import { RunPanel } from './RunPanel'
import { WorkflowCanvas, type MobilePanel } from './WorkflowCanvas'
import { useWorkflowEditor } from './useWorkflowEditor'
import { useWorkflowRun } from './useWorkflowRun'
import type { StepKind } from '../workflow'

type Props = { active: boolean; agents: Agent[]; onManageAgents: () => void }

export function WorkflowWorkspace({ active, agents, onManageAgents }: Props) {
  const [mobilePanel, setMobilePanel] = useState<MobilePanel | null>(null)
  const editor = useWorkflowEditor()
  const { name, nodes, edges } = editor.workflow
  const run = useWorkflowRun(editor.workflow, agents)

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
      <WorkflowToolbar name={name} dirty={editor.dirty} saveError={editor.saveError}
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
