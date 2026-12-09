import { useState, type ChangeEvent } from 'react'
import { CornerDownRight, PanelRight, Trash2 } from 'lucide-react'
import { branchingSteps, branchLabels, operations, stepTypes,
  type Extraction, type FlowNode, type Operation, type StepData } from '../workflow'
import type { Agent } from '../agents/agents'
import { StepIcon } from './StepNode'

type InspectorProps = {
  open: boolean
  node: FlowNode | undefined
  agents: Agent[]
  onManageAgents: () => void
  onUpdate: (data: Partial<StepData>) => void
  onDelete: () => void
}

export function NodeInspector({ open, node, agents, onManageAgents, onUpdate, onDelete }: InspectorProps) {
  return (
    <aside className={`inspector ${open ? 'mobile-open' : ''}`} aria-label="Inspector">
      <div className="inspector-title"><PanelRight size={16} /><h2>Inspector</h2></div>
      {node ? <>
        <div className="inspector-node">
          <StepIcon kind={node.data.kind} />
          <div><strong>{node.data.label || 'Untitled step'}</strong>
            <small>{stepTypes[node.data.kind].title} node</small></div>
        </div>
        <NodeConfiguration key={node.id} data={node.data} agents={agents} onManageAgents={onManageAgents} onUpdate={onUpdate} />
        {branchingSteps.includes(node.data.kind) && <Branches invoiceCheck={node.data.kind === 'invoice_check'} />}
        <div className="inspector-foot">
          <button className="delete-button" onClick={onDelete}><Trash2 size={15} /> Delete node</button>
        </div>
      </> : <p className="empty-message">Select a node on the canvas to edit its settings.</p>}
    </aside>
  )
}

type ConfigurationProps = { data: StepData } & Pick<InspectorProps, 'agents' | 'onManageAgents' | 'onUpdate'>

function NodeConfiguration({ data, agents, onManageAgents, onUpdate }: ConfigurationProps) {
  return (
    <section className="fields">
      <h3>Configuration</h3>
      <label className="field">Node name
        <input value={data.label} maxLength={80} onChange={event => onUpdate({ label: event.target.value })} />
      </label>
      {data.kind === 'agent'
        ? <AgentField agents={agents} value={data.agentId ?? ''} onManage={onManageAgents}
            onChange={agentId => onUpdate({ agentId })} />
        : <StepFields data={data} onUpdate={onUpdate} />}
    </section>
  )
}

function AgentField({ agents, value, onChange, onManage }: {
  agents: Agent[]
  value: string
  onChange: (id: string) => void
  onManage: () => void
}) {
  const selected = agents.find(agent => agent.id === value)
  return <>
    <label className="field">Saved agent
      <select value={selected?.id ?? ''} onChange={event => onChange(event.target.value)}>
        <option value="">{agents.length ? 'Select an agent' : 'No agents available'}</option>
        {agents.map(agent => <option key={agent.id} value={agent.id}>{agent.name}</option>)}
      </select>
      {selected?.description && <small>{selected.description}</small>}
    </label>
    <button className="button secondary manage-agents" onClick={onManage}>
      {agents.length ? 'Manage agents' : 'Create an agent'}
    </button>
  </>
}

function StepFields({ data, onUpdate }: Pick<ConfigurationProps, 'data' | 'onUpdate'>) {
  switch (data.kind) {
    case 'input':
      return <DocumentFields value={data.value} onChange={value => onUpdate({ value })} />
    case 'invoice_extract':
      return <ExtractionField mode={data.extraction ?? 'local'} onChange={extraction => onUpdate({ extraction })} />
    case 'invoice_check':
      return <p className="field-hint">Checks required fields, date and GSTIN formats, and whether amounts reconcile.</p>
    case 'approval':
      return <p className="field-hint">Pauses the run until a reviewer approves or rejects the record.</p>
    case 'transform':
      return <OperationField operation={data.operation ?? 'trim'} onChange={operation => onUpdate({ operation })} />
    case 'condition':
    case 'output':
      return <TextStepField kind={data.kind} value={data.value} onChange={value => onUpdate({ value })} />
  }
}

function TextStepField({ kind, value, onChange }: {
  kind: 'condition' | 'output'
  value: string
  onChange: (value: string) => void
}) {
  const condition = kind === 'condition'
  return (
    <label className="field">{condition ? 'Match keyword' : 'Result prefix'}
      <input value={value} maxLength={10000} placeholder={condition ? 'Enter a keyword' : undefined}
        onChange={event => onChange(event.target.value)} />
      <small>{condition
        ? 'Matches anywhere in the input text, regardless of case.'
        : 'Optional prefix for text output.'}</small>
    </label>
  )
}

function ExtractionField({ mode, onChange }: { mode: Extraction; onChange: (mode: Extraction) => void }) {
  return (
    <label className="field">Extraction method
      <select value={mode} onChange={event => onChange(event.target.value as Extraction)}>
        <option value="local">Local · labeled text</option>
        <option value="openai">OpenAI · structured extraction</option>
      </select>
      <small>{mode === 'openai'
        ? 'Sends invoice text to OpenAI using the server’s configured model.'
        : 'Reads fields such as “Invoice number: INV-2048” from separate lines.'}</small>
    </label>
  )
}

function OperationField({ operation, onChange }: { operation: Operation; onChange: (operation: Operation) => void }) {
  return (
    <label className="field">Operation
      <select value={operation} onChange={event => onChange(event.target.value as Operation)}>
        {Object.entries(operations).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select>
    </label>
  )
}

function DocumentFields({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const [error, setError] = useState('')

  async function loadDocument(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setError('')
    try {
      onChange(await readDocument(file))
    } catch (error) {
      setError(error instanceof Error ? error.message : 'The text file could not be read.')
    }
  }

  return <>
    <label className="field">Input text
      <textarea rows={7} value={value} maxLength={10000}
        onChange={event => { setError(''); onChange(event.target.value) }} />
    </label>
    <label className="field">Load a text file
      <input type="file" accept=".txt,text/plain" onChange={loadDocument} />
    </label>
    {error && <small className="file-error" role="alert">{error}</small>}
  </>
}

async function readDocument(file: File) {
  if (!/\.txt$/i.test(file.name) || file.size > 40_000) {
    throw new Error('Choose a .txt file under 40 KB.')
  }
  const text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
  if (!text.trim() || text.includes('\0') || text.length > 10_000) {
    throw new Error('Use a text file with 1 to 10,000 characters.')
  }
  return text
}

function Branches({ invoiceCheck }: { invoiceCheck: boolean }) {
  const labels = invoiceCheck ? branchLabels.invoice_check : branchLabels.condition
  return (
    <section className="branches">
      <h3>Output branches</h3>
      <Branch label={labels[0]} primary
        description={invoiceCheck ? 'Invoice passed validation' : 'Input contains the keyword'} />
      <Branch label={labels[1]}
        description={invoiceCheck ? 'One or more validation issues' : 'Keyword is absent from the input'} />
    </section>
  )
}

function Branch({ label, description, primary }: { label: string; description: string; primary?: boolean }) {
  return (
    <div>
      <span className={`branch-icon ${primary ? 'match' : 'otherwise'}`}><CornerDownRight size={15} /></span>
      <span><strong>{label}</strong><small>{description}</small></span>
    </div>
  )
}
