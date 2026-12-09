import { useState } from 'react'
import { Bot, Plus } from 'lucide-react'
import { AgentForm } from './AgentForm'
import { newAgent, type Agent } from './agents'

type Props = { agents: Agent[]; onSave: (agent: Agent) => void }

export function AgentLibrary({ agents, onSave }: Props) {
  const [selected, setSelected] = useState(agents[0]?.id ?? '')
  const [formVersion, setFormVersion] = useState(0)
  const agent = agents.find(agent => agent.id === selected)

  function select(id: string) {
    setSelected(id)
    setFormVersion(value => value + 1)
  }

  function save(agent: Agent) {
    onSave(agent)
    setSelected(agent.id)
  }

  return (
    <main className="agents-page">
      <header className="agents-heading">
        <span className="workflow-icon"><Bot size={23} /></span>
        <div><h1>Agents</h1><p>Configure agents to use in your workflows.</p></div>
      </header>
      <div className="agents-layout">
        <aside className="agent-list" aria-label="Saved agents">
          <button className="button secondary" onClick={() => select('')}><Plus size={16} /> New agent</button>
          {!agents.length && <p>No agents saved yet.</p>}
          {agents.map(item => (
            <button className="agent-list-item" key={item.id} aria-pressed={item.id === selected}
              onClick={() => select(item.id)}>
              <Bot size={16} /><span><strong>{item.name}</strong><small>{item.model || 'Server default'}</small></span>
            </button>
          ))}
        </aside>
        <AgentForm key={formVersion} agent={agent ?? newAgent()} onSave={save} />
      </div>
    </main>
  )
}
