import { useState } from 'react'
import type { Agent } from '../agents/agents'
import { execute, resolveReview, RunRequestError, type Decision, type RunResult, type Workflow } from '../workflow'

export function useWorkflowRun(workflow: Workflow, agents: Agent[]) {
  const [open, setOpen] = useState(false)
  const [running, setRunning] = useState(false)
  const [result, setResult] = useState<RunResult | null>(null)
  const [error, setError] = useState('')
  const waiting = result?.steps.find(step => step.status === 'waiting')

  async function run(decision?: Decision) {
    const token = result?.approval_token
    if (decision && !token) return

    setRunning(true)
    setOpen(true)
    if (!decision) setResult(null)
    setError('')
    try {
      setResult(await (decision && token ? resolveReview(token, decision) : execute(workflow, agents)))
    } catch (error) {
      if (decision && error instanceof RunRequestError && error.status === 404) setResult(null)
      setError(runErrorMessage(error))
    } finally {
      setRunning(false)
    }
  }

  return { open, toggle: () => setOpen(current => !current), running, result, waiting, error, run }
}

function runErrorMessage(error: unknown) {
  if (error instanceof TypeError) return 'Could not reach the run API. Check that FastAPI is running.'
  return error instanceof Error ? error.message : 'The workflow could not run.'
}
