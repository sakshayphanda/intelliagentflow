export const toolLabels = {
  count_words: { name: 'Word count', description: 'Count words in a piece of text.' },
  extract_invoice_fields: { name: 'Invoice fields', description: 'Read labeled fields from invoice text.' },
  search_demo_docs: { name: 'Search demo documents', description: 'Find passages from the sample returns and shipping policies.' },
}

export type ToolName = keyof typeof toolLabels
export type Agent = {
  id: string
  name: string
  description: string
  model: string
  prompt: string
  tools: ToolName[]
  mcpTools?: string[]
}

const agentStorageKey = 'intelliflow.agents.v1'

export function newAgent(): Agent {
  return { id: '', name: '', description: '', model: '', prompt: '', tools: [] }
}

export function loadAgents(): Agent[] {
  try {
    const saved = JSON.parse(localStorage.getItem(agentStorageKey) ?? '[]')
    return Array.isArray(saved) ? saved : []
  } catch {
    return []
  }
}

export function saveAgents(agents: Agent[]) {
  localStorage.setItem(agentStorageKey, JSON.stringify(agents))
}
