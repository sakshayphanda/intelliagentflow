import { Fragment, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Bot, FileText, Paperclip, Plus, Send, X } from 'lucide-react'
import { extractPdf, sendChat, type ChatReply, type Message, type PdfDocument } from './api'

type Exchange = { question: string; reply: ChatReply }

export function ChatWorkspace({ active }: { active: boolean }) {
  const [exchanges, setExchanges] = useState<Exchange[]>([])
  const [text, setText] = useState('')
  const [pendingQuestion, setPendingQuestion] = useState('')
  const [attachment, setAttachment] = useState<(PdfDocument & { name: string }) | null>(null)
  const [uploading, setUploading] = useState(false)
  const [allowFallback, setAllowFallback] = useState(false)
  const [error, setError] = useState('')
  const fileInput = useRef<HTMLInputElement>(null)
  const end = useRef<HTMLDivElement>(null)
  const busy = uploading || Boolean(pendingQuestion)

  useEffect(() => {
    if (active) end.current?.scrollIntoView({ block: 'nearest' })
  }, [active, exchanges, pendingQuestion])

  function changeDocument(document: typeof attachment) {
    setAttachment(document)
    setExchanges([])
    setText('')
    setAllowFallback(false)
    setError('')
  }

  async function attach(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file || busy) return
    if ((exchanges.length || text.trim()) && !window.confirm('Attach a PDF and start a new conversation?')) return
    setUploading(true)
    setError('')
    try {
      changeDocument({ ...await extractPdf(file), name: file.name })
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Could not read the PDF.')
    } finally {
      setUploading(false)
    }
  }

  function reset() {
    if ((exchanges.length || text.trim()) && !window.confirm('Start a new conversation?')) return
    changeDocument(null)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const question = text.trim()
    if (!question || busy) return
    setError('')
    setPendingQuestion(question)
    const history = exchanges.slice(-6).flatMap<Message>(({ question, reply }) => [
      { role: 'user', content: question }, { role: 'assistant', content: reply.content.slice(0, 4_000) },
    ])
    try {
      const reply = await sendChat([...history, { role: 'user', content: question }], attachment?.pages ?? [], allowFallback)
      setExchanges(current => [...current, { question, reply }])
      setText('')
    } catch (error) {
      setError(error instanceof Error ? error.message : 'Could not send the message.')
    } finally {
      setPendingQuestion('')
    }
  }

  if (!active) return null
  return <main className="chat-workspace" aria-label="Chat workspace">
    <header className="chat-header">
      <span className="workflow-icon"><Bot size={22} /></span>
      <div><h1>Chat</h1><p>{attachment ? 'Ask about your PDF' : 'Ask a question or attach a PDF'}</p></div>
      <button className="button secondary" type="button" disabled={busy} onClick={reset}><Plus size={16} /> New chat</button>
    </header>

    <div className="chat-transcript" role="log" aria-label="Conversation">
      {!exchanges.length && !pendingQuestion && <div className="chat-empty">
        {attachment ? <FileText size={27} /> : <Bot size={27} />}
        <strong>{attachment ? attachment.name : 'Start a conversation'}</strong>
        {attachment && <span>{attachment.page_count} {attachment.page_count === 1 ? 'page' : 'pages'}</span>}
      </div>}
      {exchanges.map(({ question, reply }, index) => <Fragment key={index}>
        <Question text={question} />
        <article className="chat-message assistant">
          <small>{reply.provider}</small>
          <p>{reply.content}</p>
          {reply.passages.length > 0 && <details className="chat-sources">
            <summary>PDF excerpts</summary>
            {reply.passages.map(({ page, text }, index) => <blockquote key={index}>
              <strong>Page {page}</strong><p>{text}</p>
            </blockquote>)}
          </details>}
        </article>
      </Fragment>)}
      {pendingQuestion && <><Question text={pendingQuestion} /><p className="chat-status" role="status">Waiting for a reply…</p></>}
      <div ref={end} />
    </div>

    <form className="chat-compose" onSubmit={submit}>
      {attachment && <div className="chat-attachment">
        <FileText size={16} /><span title={attachment.name}>{attachment.name}</span>
        <button className="icon-button" aria-label="Remove PDF" type="button" disabled={busy} onClick={reset}><X size={15} /></button>
      </div>}
      <div className="chat-compose-row">
        <input ref={fileInput} type="file" accept=".pdf,application/pdf" hidden onChange={attach} />
        <button className="icon-button" type="button" disabled={busy} aria-label="Attach PDF" title="Attach PDF"
          onClick={() => fileInput.current?.click()}><Paperclip size={20} /></button>
        <textarea aria-label="Message" rows={2} maxLength={4_000} value={text} disabled={busy}
          placeholder={attachment ? 'Ask about this PDF…' : 'Type a message…'} onChange={event => setText(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault()
              event.currentTarget.form?.requestSubmit()
            }
          }} />
        <button className="button primary" type="submit" disabled={busy || !text.trim()}><Send size={15} /> Send</button>
      </div>
      {attachment && <label className="chat-fallback">
        <input type="checkbox" checked={allowFallback} disabled={busy} onChange={event => setAllowFallback(event.target.checked)} />
        Allow OpenAI fallback for PDF excerpts
      </label>}
      {uploading && <p role="status">Reading PDF…</p>}
      {error && <p className="error-message" role="alert">{error}</p>}
    </form>
  </main>
}

function Question({ text }: { text: string }) {
  return <article className="chat-message question"><small>You</small><p>{text}</p></article>
}
