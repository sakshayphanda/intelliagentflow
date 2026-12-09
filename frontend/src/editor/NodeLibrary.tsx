import { useState } from 'react'
import { ArrowDownRight, GripVertical, Search, X } from 'lucide-react'
import { invoiceWorkspace, nodeDragType, stepTypes, type StepKind } from '../workflow'
import { StepIcon } from './StepNode'

const nodeGroups: { title: string; kinds: StepKind[] }[] = [
  { title: 'Workflow', kinds: ['input', 'output'] },
  { title: 'Invoice processing', kinds: ['invoice_extract', 'invoice_check'] },
  { title: 'Agents', kinds: ['agent'] },
  { title: 'Logic', kinds: ['condition', 'transform', 'approval'] },
]

type LibraryProps = {
  open: boolean
  hasInput: boolean
  hasInvoiceExtractor: boolean
  onInsert: (kind: StepKind) => void
}

export function NodeLibrary({ open, hasInput, hasInvoiceExtractor, onInsert }: LibraryProps) {
  const [search, setSearch] = useState('')
  const query = search.trim().toLowerCase()
  const groups = nodeGroups.map(group => ({
    ...group, kinds: group.kinds.filter(kind => matches(kind, query)),
  })).filter(group => group.kinds.length > 0)

  return (
    <aside className={`library ${open ? 'mobile-open' : ''}`} aria-label="Node library">
      <div className="library-heading"><h2>Node library</h2><p>Drag nodes onto the canvas to build a workflow.</p></div>
      <label className="search-box">
        <Search size={16} />
        <input aria-label="Search nodes" placeholder="Search nodes…" value={search}
          onChange={event => setSearch(event.target.value)} />
        {search && <button className="icon-button" title="Clear search" aria-label="Clear search"
          onClick={() => setSearch('')}><X size={14} /></button>}
      </label>
      <div className="library-items">
        {groups.map(group => <section className="node-group" key={group.title}>
          <h3>{group.title}</h3>
          {group.kinds.map(kind => <PaletteItem key={kind} kind={kind}
            disabled={kind === 'input' && hasInput} onInsert={onInsert} />)}
        </section>)}
        {!groups.length && <p className="empty-message">No nodes match your search.</p>}
      </div>
      <div className="library-foot">
        {!invoiceWorkspace && !hasInvoiceExtractor
          ? <a href="?example=invoice" target="_blank" rel="noreferrer">Open invoice example <ArrowDownRight size={14} /></a>
          : <><ArrowDownRight size={15} /> Drag from a port to connect nodes.</>}
      </div>
    </aside>
  )
}

function matches(kind: StepKind, query: string) {
  const { title, description } = stepTypes[kind]
  return `${title} ${description}`.toLowerCase().includes(query)
}

function PaletteItem({ kind, disabled, onInsert }: {
  kind: StepKind
  disabled: boolean
  onInsert: LibraryProps['onInsert']
}) {
  const { title, description } = stepTypes[kind]
  return (
    <button className="palette-item" draggable disabled={disabled}
      onDragStart={event => {
        event.dataTransfer.setData(nodeDragType, kind)
        event.dataTransfer.effectAllowed = 'move'
      }}
      onClick={() => onInsert(kind)}>
      <StepIcon kind={kind} />
      <span className="palette-text"><strong>{title}</strong><small>{description}</small></span>
      <GripVertical className="grip" size={15} />
    </button>
  )
}
