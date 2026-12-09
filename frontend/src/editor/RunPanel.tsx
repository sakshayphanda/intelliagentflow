import { Check, ChevronDown, Download, SquareTerminal } from 'lucide-react'
import { InvoiceDetails } from '../InvoiceDetails'
import { downloadInvoice, type Decision, type RunResult, type StepResult, type StepValue } from '../workflow'

type PanelProps = {
  open: boolean
  running: boolean
  result: RunResult | null
  waiting: StepResult | undefined
  error: string
  onToggle: () => void
  onReview: (decision: Decision) => void
}

export function RunPanel({ open, running, result, waiting, error, onToggle, onReview }: PanelProps) {
  return (
    <section className="run-panel">
      <button className="run-toggle" onClick={onToggle} aria-expanded={open}>
        <SquareTerminal size={17} /><strong>Run results</strong>
        <RunStatus running={running} result={result} waiting={waiting} />
        {error && <span className="run-badge error">Run failed</span>}
        <ChevronDown size={16} className={open ? 'chevron open' : 'chevron'} />
      </button>
      {open && <div className="run-content" aria-live="polite">
        {error && <p className="error-message">{error}</p>}
        {running && <p>Executing workflow…</p>}
        {!running && !result && !error && <p>Run the workflow to see step results and output.</p>}
        {waiting && <ApprovalCard step={waiting} running={running} onReview={onReview} />}
        {result && <RunOutputs result={result} />}
      </div>}
    </section>
  )
}

function RunStatus({ running, result, waiting }: Pick<PanelProps, 'running' | 'result' | 'waiting'>) {
  if (running) return <span className="run-badge">Running</span>
  if (waiting) return <span className="run-badge pending">Awaiting approval</span>
  if (!result) return null
  if (result.steps.some(step => step.status === 'rejected')) {
    return <span className="run-badge error">Rejected</span>
  }
  return <span className="run-badge success"><Check size={13} /> Completed</span>
}

function ApprovalCard({ step, running, onReview }: { step: StepResult } & Pick<PanelProps, 'running' | 'onReview'>) {
  return (
    <div className="result-output review-card">
      <strong>{step.label}</strong>
      {step.value && <ResultValue value={step.value} />}
      <div className="review-actions">
        <button className="button primary" disabled={running} onClick={() => onReview('approve')}>Approve</button>
        <button className="button secondary" disabled={running} onClick={() => onReview('reject')}>Reject</button>
      </div>
    </div>
  )
}

function RunOutputs({ result }: { result: RunResult }) {
  return <>
    {result.outputs.map(output => <OutputCard key={output.id} output={output} />)}
    <ol className="run-steps">
      {result.steps.map(step => <li key={step.id}><span>{step.label}</span>
        <small>{step.route_label || step.status}</small>
      </li>)}
    </ol>
  </>
}

function OutputCard({ output }: { output: StepResult }) {
  const { label, value } = output
  return (
    <div className="result-output">
      <div className="result-heading">
        <strong>{label}</strong>
        {value && typeof value !== 'string' &&
          <button className="button secondary" onClick={() => downloadInvoice(value)}>
            <Download size={14} /> Download JSON
          </button>}
      </div>
      <ResultValue value={value} />
    </div>
  )
}

function ResultValue({ value }: { value: StepValue }) {
  return typeof value === 'string' || !value ? <pre>{value}</pre> : <InvoiceDetails value={value} />
}
