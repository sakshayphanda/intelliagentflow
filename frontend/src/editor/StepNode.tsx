import { Handle, Position, type NodeProps } from '@xyflow/react'
import { branchingSteps, operations, stepTypes, type FlowNode, type StepData, type StepKind } from '../workflow'

export function StepIcon({ kind }: { kind: StepKind }) {
  const { icon: Icon, color } = stepTypes[kind]
  return <span className={`step-icon ${color}`}><Icon size={17} strokeWidth={1.9} /></span>
}

export function StepNode({ data, selected }: NodeProps<FlowNode>) {
  const { kind, label } = data
  const branches = branchingSteps.includes(kind)
  const description = describeStep(data)

  return (
    <div className={`step-node ${selected ? 'is-selected' : ''}`}>
      {kind !== 'input' && <Handle position={Position.Top} type="target" />}
      <div className="step-body">
        <StepIcon kind={kind} />
        <div className="step-text"><strong>{label || 'Untitled step'}</strong><span>{description}</span></div>
      </div>
      {branches && <>
        <Handle id="true" position={Position.Bottom} type="source" style={{ left: '27%' }} />
        <Handle id="false" position={Position.Bottom} type="source" style={{ left: '73%' }} />
      </>}
      {kind !== 'output' && !branches && <Handle position={Position.Bottom} type="source" />}
    </div>
  )
}


function describeStep({ kind, value, operation, extraction }: StepData) {
  switch (kind) {
    case 'input':
      return value.split('\n')[0] || stepTypes.input.description
    case 'invoice_extract':
      return extraction === 'openai' ? 'OpenAI extraction' : 'Local extraction'
    case 'condition':
      return `Contains “${value || '…'}”`
    case 'transform':
      return operations[operation ?? 'trim']
    default:
      return value || stepTypes[kind].description
  }
}
