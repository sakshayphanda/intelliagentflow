import { useState, type FormEvent } from 'react'
import { Save } from 'lucide-react'
import { toolLabels, type Agent, type ToolName } from './agents'

type Props = { agent: Agent; onSave: (agent: Agent) => void }

export function AgentForm({ agent, onSave }: Props) {
  const [draft, setDraft] = useState(agent)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  function update(fields: Partial<Agent>) {
    setDraft(current => ({ ...current, ...fields }))
    setStatus('')
    setError('')
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const name = draft.name.trim()
    const prompt = draft.prompt.trim()
    if (!name || !prompt) {
      setError('Enter a name and system prompt.')
      return
    }

    const saved = { ...draft, name, prompt, model: draft.model.trim(), id: draft.id || crypto.randomUUID() }
    try {
      onSave(saved)
      setDraft(saved)
      setStatus('Agent saved')
    } catch {
      setError('Browser storage is unavailable.')
    }
  }

  return (
    <form className="agent-form" onSubmit={submit}>
      <h2>{draft.id ? 'Edit agent' : 'Create agent'}</h2>
      <AgentFields draft={draft} onUpdate={update} />
      <ToolPicker tools={draft.tools} onChange={tools => update({ tools })} />
      <McpToolPicker selected={draft.mcpTools ?? []} onChange={mcpTools => update({ mcpTools })} />
      <div className="agent-form-actions">
        <button className="button primary" type="submit"><Save size={16} /> Save agent</button>
        <span role="status">{status}</span>
        {error && <span className="error-message" role="alert">{error}</span>}
      </div>
    </form>
  )
}

function AgentFields({ draft, onUpdate }: { draft: Agent; onUpdate: (fields: Partial<Agent>) => void }) {
  return <>
    <label className="field">Agent name
      <input value={draft.name} maxLength={80} required onChange={event => onUpdate({ name: event.target.value })} />
    </label>
    <label className="field">Description
      <input value={draft.description} maxLength={300} onChange={event => onUpdate({ description: event.target.value })} />
    </label>
    <label className="field">OpenAI fallback model
      <input value={draft.model} maxLength={120} placeholder="Server default"
        onChange={event => onUpdate({ model: event.target.value })} />
      <small>Runs use Ollama first, then OpenAI if Ollama fails. This model overrides the OpenAI fallback only.</small>
    </label>
    <label className="field">System prompt
      <textarea rows={6} value={draft.prompt} maxLength={6000} required
        placeholder="Summarize the incoming text in three bullets."
        onChange={event => onUpdate({ prompt: event.target.value })} />
    </label>
  </>
}

function ToolPicker({ tools, onChange }: { tools: ToolName[]; onChange: (tools: ToolName[]) => void }) {
  return (
    <fieldset className="agent-tools">
      <legend>Allowed tools</legend>
      {(Object.keys(toolLabels) as ToolName[]).map(tool => (
        <label key={tool}>
          <input type="checkbox" checked={tools.includes(tool)} onChange={event => onChange(
            event.target.checked ? [...tools, tool] : tools.filter(current => current !== tool),
          )} />
          <span><strong>{toolLabels[tool].name}</strong><small>{toolLabels[tool].description}</small></span>
        </label>
      ))}
    </fieldset>
  )
}

type McpTool = { name: string; description: string }

function McpToolPicker({ selected, onChange }: { selected: string[]; onChange: (tools: string[]) => void }) {
  const [available, setAvailable] = useState<McpTool[]>([])
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState('')

  async function loadTools() {
    setLoading(true)
    setStatus('')
    try {
      const response = await fetch('/api/mcp/tools')
      if (!response.ok) throw new Error()
      const tools: McpTool[] = await response.json()
      setAvailable(tools)
      if (!tools.length) setStatus('No approved MCP tools are available on the server.')
    } catch {
      setAvailable([])
      setStatus('Could not load MCP tools. Check the server configuration.')
    } finally {
      setLoading(false)
    }
  }

  const saved = selected.filter(name => !available.some(tool => tool.name === name))
  const options = [...available, ...saved.map(name => ({ name, description: 'Saved selection' }))]
  return (
    <fieldset className="agent-tools">
      <legend>MCP tools</legend>
      <button className="button" type="button" disabled={loading} onClick={loadTools}>
        {loading ? 'Loading…' : 'Load MCP tools'}
      </button>
      {status && <small role="status">{status}</small>}
      {options.map(({ name, description }) => (
        <label key={name}>
          <input type="checkbox" checked={selected.includes(name)}
            disabled={selected.length >= 20 && !selected.includes(name)}
            onChange={event => onChange(event.target.checked ? [...selected, name] : selected.filter(tool => tool !== name))} />
          <span><strong>{name.replace(/^mcp_/, '')}</strong><small>{description}</small></span>
        </label>
      ))}
    </fieldset>
  )
}
