import { useRef, useState } from 'react'
import {
  addEdge, useEdgesState, useNodesState, useReactFlow, type Connection, type Edge, type XYPosition,
} from '@xyflow/react'
import { serialize, stepTypes, type Workflow, type FlowNode, type StepData, type StepKind } from '../workflow'

export function useWorkflowEditor(initial: Workflow, onSave: (workflow: Workflow) => void) {
  const [name, setName] = useState(initial.name)
  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNode>(initialSelection(initial.nodes))
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(initial.edges)
  const canvasRef = useRef<HTMLDivElement>(null)
  const flow = useReactFlow<FlowNode, Edge>()
  const selected = nodes.find(node => node.selected)
  const workflow = { name, nodes, edges }
  const serialized = serialize(workflow)
  const [snapshot, setSnapshot] = useState(() => serialize(initial))
  const [saveError, setSaveError] = useState('')

  function save() {
    const savedName = name.trim() || 'Untitled workflow'
    const saved = serialize({ ...workflow, name: savedName })
    try {
      onSave(JSON.parse(saved))
      setName(savedName)
      setSnapshot(saved)
      setSaveError('')
    } catch {
      setSaveError('Browser storage is unavailable.')
    }
  }

  function insert(kind: StepKind, position?: XYPosition) {
    const location = position ?? nextNodePosition(nodes, canvasCenter())
    const node: FlowNode = {
      id: crypto.randomUUID(), type: 'step', position: location, selected: true,
      data: { kind, label: stepTypes[kind].title, value: '' },
    }
    setNodes(current => [...current.map(existing => ({ ...existing, selected: false })), node])
  }

  function canvasCenter() {
    const bounds = canvasRef.current?.getBoundingClientRect()
    if (!bounds) return { x: 0, y: 0 }
    return flow.screenToFlowPosition({ x: bounds.left + bounds.width / 2, y: bounds.top + bounds.height / 2 })
  }

  function updateStep(data: Partial<StepData>) {
    setNodes(current => current.map(node => node.id === selected?.id
      ? { ...node, data: { ...node.data, ...data } } : node))
  }

  function deleteStep() {
    if (selected) void flow.deleteElements({ nodes: [selected] })
  }

  return {
    canvasRef, workflow, setName, selected, onNodesChange, onEdgesChange, insert, updateStep, deleteStep,
    canConnect: (connection: Connection | Edge) => canConnect(connection, edges),
    connect: (connection: Connection) => setEdges(current => addEdge(connection, current)),
    save, dirty: serialized !== snapshot, saveError,
  }
}

function initialSelection(nodes: FlowNode[]) {
  const selectedId = nodes.some(node => node.id === 'invoice-extract') ? 'invoice-extract' : 'condition'
  return nodes.map(node => ({ ...node, selected: node.id === selectedId }))
}

function nextNodePosition(nodes: FlowNode[], center: XYPosition) {
  let position = { x: center.x - 112, y: center.y - 40 }
  while (nodes.some(node => Math.abs(node.position.x - position.x) < 220 &&
    Math.abs(node.position.y - position.y) < 80)) {
    position = { x: position.x + 38, y: position.y + 62 }
  }
  return position
}

function canConnect({ source, target }: Connection | Edge, edges: Edge[]) {
  if (source === target || edges.some(edge => edge.target === target)) return false
  const seen = new Set<string>()
  const pending = [target]
  while (pending.length) {
    const current = pending.pop()!
    if (current === source) return false
    if (seen.has(current)) continue
    seen.add(current)
    pending.push(...edges.filter(edge => edge.source === current).map(edge => edge.target))
  }
  return true
}
