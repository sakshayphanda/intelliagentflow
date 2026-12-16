import type { Edge, Node } from '@xyflow/react'
import { ArrowDownToLine, ArrowUpFromLine, Bot, ClipboardCheck, FileSearch, GitBranch, ShieldCheck, WandSparkles } from 'lucide-react'
import type { Agent } from './agents/agents'

export const stepTypes = {
  input: { icon: ArrowDownToLine, title: 'Input', description: 'Start with a text input', color: 'mint' },
  transform: { icon: WandSparkles, title: 'Transform', description: 'Modify text from a step', color: 'blue' },
  condition: { icon: GitBranch, title: 'Condition', description: 'Route by a keyword match', color: 'violet' },
  invoice_extract: { icon: FileSearch, title: 'Extract invoice', description: 'Read key fields from invoice text', color: 'blue' },
  invoice_check: { icon: ClipboardCheck, title: 'Validate invoice', description: 'Check fields, amounts, and GST', color: 'violet' },
  agent: { icon: Bot, title: 'AI agent', description: 'Run a saved agent', color: 'violet' },
  approval: { icon: ShieldCheck, title: 'Approval', description: 'Pause for human review', color: 'amber' },
  output: { icon: ArrowUpFromLine, title: 'Output', description: 'Return a workflow result', color: 'amber' },
}

export type StepKind = keyof typeof stepTypes
export type Operation = 'trim' | 'uppercase' | 'lowercase'
export type Extraction = 'local' | 'openai'
export type PolicySearch = 'off' | 'lexical' | 'hybrid'
export type StepData = {
  kind: StepKind
  label: string
  value: string
  operation?: Operation
  extraction?: Extraction
  policy?: PolicySearch
  agentId?: string
}
export const nodeDragType = 'application/intelliflow'
export const branchingSteps: StepKind[] = ['condition', 'invoice_check']

export const branchLabels = {
  condition: ['Match', 'Else'],
  invoice_check: ['Valid', 'Needs review'],
} as const

export const invoiceFields = {
  invoice_number: 'Invoice number',
  supplier: 'Supplier',
  invoice_date: 'Invoice date',
  supplier_gstin: 'Supplier GSTIN',
  currency: 'Currency',
  subtotal: 'Subtotal',
  gst_rate: 'GST rate',
  gst_amount: 'GST amount',
  total: 'Total',
}

export type Invoice = Record<keyof typeof invoiceFields, string | null>
export type CheckedInvoice = {
  invoice: Invoice
  issues: string[]
  review: string | null
  policy_evidence?: { citation: string; text: string }[]
}
export type StepValue = string | Invoice | CheckedInvoice | null
export type FlowNode = Node<StepData, 'step'>
export type Workflow = { name: string; nodes: FlowNode[]; edges: Edge[] }
export type StepResult = {
  id: string
  label: string
  status: 'completed' | 'skipped' | 'waiting' | 'approved' | 'rejected'
  value: StepValue
  route_label: string | null
}
export type RunResult = { steps: StepResult[]; outputs: StepResult[]; approval_token: string | null }
export type Decision = 'approve' | 'reject'

export class RunRequestError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

export const operations: Record<Operation, string> = {
  trim: 'Trim whitespace',
  uppercase: 'Convert to uppercase',
  lowercase: 'Convert to lowercase',
}

const invoiceExample = `Invoice number: INV-2048
Supplier: Meridian Office Supplies
Invoice date: 2026-11-24
Supplier GSTIN: 27ABCDE1234F1Z5
Currency: INR
Subtotal: 10000.00
GST rate: 18%
GST amount: 1800.00
Total: 11800.00`

export const starter: Workflow = {
  name: 'Invoice processing',
  nodes: [
    { id: 'invoice-input', type: 'step', position: { x: 176, y: 0 },
      data: { kind: 'input', label: 'Invoice document', value: invoiceExample } },
    { id: 'invoice-extract', type: 'step', position: { x: 176, y: 106 },
      data: { kind: 'invoice_extract', label: 'Extract invoice fields', value: '', extraction: 'local' } },
    { id: 'invoice-check', type: 'step', position: { x: 176, y: 212 },
      data: { kind: 'invoice_check', label: 'Validate invoice & GST', value: '' } },
    { id: 'invoice-ready', type: 'step', position: { x: 0, y: 348 },
      data: { kind: 'output', label: 'Validated invoice', value: '' } },
    { id: 'invoice-approval', type: 'step', position: { x: 352, y: 348 },
      data: { kind: 'approval', label: 'Review flagged invoice', value: '' } },
    { id: 'invoice-reviewed', type: 'step', position: { x: 352, y: 454 },
      data: { kind: 'output', label: 'Approved with exceptions', value: '' } },
  ],
  edges: [
    { id: 'invoice-input-extract', source: 'invoice-input', target: 'invoice-extract' },
    { id: 'invoice-extract-check', source: 'invoice-extract', target: 'invoice-check' },
    { id: 'invoice-check-ready', source: 'invoice-check', target: 'invoice-ready', sourceHandle: 'true' },
    { id: 'invoice-check-review', source: 'invoice-check', target: 'invoice-approval', sourceHandle: 'false' },
    { id: 'invoice-review-output', source: 'invoice-approval', target: 'invoice-reviewed' },
  ],
}

export const invoiceWorkspace = new URLSearchParams(window.location.search).get('example') === 'invoice'
const legacyStorageKey = invoiceWorkspace ? 'intelliflow.invoice.v1' : 'intelliflow.workflow.v1'
const libraryStorageKey = invoiceWorkspace ? 'intelliflow.invoice-library.v1' : 'intelliflow.workflow-library.v1'

export type SavedWorkflow = Workflow & { id: string }
export type WorkflowLibrary = { workflows: SavedWorkflow[]; activeId: string | null }

export function blankWorkflow(): SavedWorkflow {
  return { id: crypto.randomUUID(), name: 'Untitled workflow', nodes: [], edges: [] }
}

export function serialize(workflow: Workflow): string {
  const { name, nodes, edges } = workflow
  return JSON.stringify({
    name,
    nodes: nodes.map(({ id, type, position, data }) => ({ id, type, position, data })),
    edges: edges.map(({ id, source, target, sourceHandle }) => ({ id, source, target, sourceHandle })),
  })
}

export function loadWorkflowLibrary(): WorkflowLibrary {
  try {
    const saved = localStorage.getItem(libraryStorageKey)
    if (saved) return JSON.parse(saved)
    const legacy = localStorage.getItem(legacyStorageKey)
    if (legacy) {
      const workflow = { ...JSON.parse(legacy), id: 'legacy' }
      return { workflows: [workflow], activeId: workflow.id }
    }
  } catch {
    // The editor still opens if browser storage is unavailable.
  }
  return { workflows: [], activeId: null }
}

export function saveWorkflowLibrary(library: WorkflowLibrary) {
  localStorage.setItem(libraryStorageKey, JSON.stringify(library))
}

async function sendRun(path: string, payload: unknown, workflow?: Workflow): Promise<RunResult> {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    if (typeof body?.detail === 'string') throw new RunRequestError(body.detail, response.status)
    if (Array.isArray(body?.detail)) {
      const issue = body.detail[0]
      const field = issue?.loc?.at(-1)
      const node = workflow?.nodes[issue?.loc?.[2]]
      throw new Error(node ? `${node.data.label || 'Unnamed step'} · ${field}: ${issue.msg}` : issue?.msg)
    }
    throw new Error('The run API is unavailable. Start the FastAPI server and try again.')
  }
  return response.json()
}

export function execute(workflow: Workflow, agents: Agent[]): Promise<RunResult> {
  const agentIds = new Set(workflow.nodes.filter(node => node.data.kind === 'agent').map(node => node.data.agentId))
  return sendRun('/api/run', {
    agents: agents.filter(agent => agentIds.has(agent.id)),
    nodes: workflow.nodes.map(({ id, data }) => ({ id, ...data })),
    edges: workflow.edges.map(({ source, target, sourceHandle }) => ({ source, target, port: sourceHandle })),
  }, workflow)
}

export function resolveReview(token: string, decision: Decision): Promise<RunResult> {
  return sendRun(`/api/run/${encodeURIComponent(token)}/review`, { decision })
}

export function downloadInvoice(value: Invoice | CheckedInvoice) {
  const invoice = 'invoice' in value ? value.invoice : value
  const filename = invoice.invoice_number?.replace(/[^a-zA-Z0-9_-]+/g, '-').slice(0, 80)
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2) + '\n'], { type: 'application/json' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${filename || 'invoice'}.json`
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
