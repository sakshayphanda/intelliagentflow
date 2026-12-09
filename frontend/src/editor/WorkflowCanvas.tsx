import type { DragEvent, Ref } from 'react'
import {
  Background, BaseEdge, EdgeLabelRenderer, getSmoothStepPath, MiniMap, ReactFlow,
  useReactFlow, useStore, useViewport,
  type Connection, type Edge, type EdgeProps, type OnEdgesChange, type OnNodesChange, type XYPosition,
} from '@xyflow/react'
import { Box, Focus, GitFork, Layers3, Minus, PanelRight, Plus } from 'lucide-react'
import { branchLabels, nodeDragType, stepTypes, type FlowNode, type StepKind } from '../workflow'
import { StepNode } from './StepNode'

export type MobilePanel = 'library' | 'inspector'

function BranchEdge(props: EdgeProps) {
  const [path, x, y] = getSmoothStepPath({ ...props, borderRadius: 13 })
  const branch = props.sourceHandleId
  const invoiceCheck = useStore(state => state.nodeLookup.get(props.source)?.data.kind === 'invoice_check')
  const labels = invoiceCheck ? branchLabels.invoice_check : branchLabels.condition
  return <>
    <BaseEdge id={props.id} path={path} style={{ stroke: props.selected ? '#6252df' : '#9da5ba', strokeWidth: 1.65 }} />
    {branch && <EdgeLabelRenderer>
      <span className={`edge-label ${branch === 'true' ? 'match' : 'otherwise'}`}
        style={{ transform: `translate(-50%, -50%) translate(${x}px,${y}px)` }}>
        {labels[branch === 'true' ? 0 : 1]}
      </span>
    </EdgeLabelRenderer>}
  </>
}

const nodeTypes = { step: StepNode }
const edgeTypes = { branch: BranchEdge }
const edgeOptions = { type: 'branch' }
const initialFit = { padding: 0.28, maxZoom: 1.12 }

type CanvasProps = {
  canvasRef: Ref<HTMLDivElement>
  nodes: FlowNode[]
  edges: Edge[]
  onNodesChange: OnNodesChange<FlowNode>
  onEdgesChange: OnEdgesChange<Edge>
  onConnect: (connection: Connection) => void
  canConnect: (connection: Connection | Edge) => boolean
  onInsert: (kind: StepKind, position: XYPosition) => void
  onTogglePanel: (panel: MobilePanel) => void
}

export function WorkflowCanvas({
  canvasRef, nodes, edges, onNodesChange, onEdgesChange, onConnect, canConnect, onInsert, onTogglePanel,
}: CanvasProps) {
  const flow = useReactFlow()

  function drop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault()
    const kind = event.dataTransfer.getData(nodeDragType)
    if (!Object.hasOwn(stepTypes, kind)) return
    const position = flow.screenToFlowPosition({ x: event.clientX, y: event.clientY })
    onInsert(kind as StepKind, position)
  }

  return <>
    <div className="canvas-header">
      <button className="icon-button mobile-toggle" aria-label="Toggle node library"
        onClick={() => onTogglePanel('library')}><Layers3 size={17} /></button>
      <span><GitFork size={16} /> Canvas</span>
      <button className="icon-button mobile-toggle" aria-label="Toggle inspector"
        onClick={() => onTogglePanel('inspector')}><PanelRight size={17} /></button>
    </div>
    <div className="canvas" ref={canvasRef} onDragOver={event => event.preventDefault()} onDrop={drop}>
      <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes}
        defaultEdgeOptions={edgeOptions} onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
        isValidConnection={canConnect} onConnect={onConnect}
        fitView fitViewOptions={initialFit} minZoom={0.2} maxZoom={2} connectionRadius={25}
        deleteKeyCode={['Backspace', 'Delete']}>
        <Background gap={21} size={1.5} color="#d1d6e4" />
        <MiniMap className="minimap" nodeColor={node => node.selected ? '#a093ed' : '#d6dbe7'}
          nodeStrokeWidth={2} maskColor="rgba(238, 240, 248, 0.62)" pannable zoomable />
      </ReactFlow>
      <CanvasZoom />
      {!nodes.length && <div className="canvas-empty"><Box size={26} /><strong>Build your workflow</strong><span>Add a node from the library to get started.</span></div>}
    </div>
  </>
}

function CanvasZoom() {
  const flow = useReactFlow()
  const { zoom } = useViewport()
  return (
    <div className="zoom-controls" aria-label="Canvas zoom">
      <button className="icon-button" title="Zoom out" aria-label="Zoom out" onClick={() => flow.zoomOut({ duration: 180 })}><Minus size={16} /></button>
      <output aria-label="Current zoom">{Math.round(zoom * 100)}%</output>
      <button className="icon-button" title="Zoom in" aria-label="Zoom in" onClick={() => flow.zoomIn({ duration: 180 })}><Plus size={16} /></button>
      <button className="icon-button fit" title="Fit workflow" aria-label="Fit workflow" onClick={() => flow.fitView({ ...initialFit, duration: 240 })}><Focus size={16} /></button>
    </div>
  )
}
