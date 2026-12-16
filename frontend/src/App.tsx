import { useState } from 'react'
import { AgentLibrary } from './agents/AgentLibrary'
import { loadAgents, saveAgents, type Agent } from './agents/agents'
import { ChatWorkspace } from './chat/ChatWorkspace'
import { EditorHeader, type WorkspaceView } from './editor/EditorHeader'
import { WorkflowWorkspace } from './editor/WorkflowWorkspace'

export default function App() {
  const [view, setView] = useState<WorkspaceView>('builder')
  const [agents, setAgents] = useState(loadAgents)

  function saveAgent(agent: Agent) {
    const exists = agents.some(item => item.id === agent.id)
    const updated = exists ? agents.map(item => item.id === agent.id ? agent : item) : [...agents, agent]
    saveAgents(updated)
    setAgents(updated)
  }

  return (
    <div className="app">
      <EditorHeader view={view} onNavigate={setView} />
      {view === 'agents' && <AgentLibrary agents={agents} onSave={saveAgent} />}
      <ChatWorkspace active={view === 'chat'} />
      <WorkflowWorkspace active={view === 'builder'} agents={agents} onManageAgents={() => setView('agents')} />
    </div>
  )
}
