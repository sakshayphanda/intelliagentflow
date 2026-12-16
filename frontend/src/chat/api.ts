export type PdfPage = { page: number; text: string }
export type PdfDocument = { page_count: number; pages: PdfPage[] }
export type Message = { role: 'user' | 'assistant'; content: string }
export type ChatReply = { content: string; provider: 'Ollama' | 'OpenAI'; passages: PdfPage[] }

async function readResponse<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => null)
  if (!response.ok || !body) {
    const detail = body?.detail
    throw new Error(typeof detail === 'string' ? detail : detail?.[0]?.msg ?? 'The API could not complete the request.')
  }
  return body
}

export async function extractPdf(file: File): Promise<PdfDocument> {
  if (!/\.pdf$/i.test(file.name) || file.size > 5_000_000) throw new Error('Choose a PDF no larger than 5 MB.')
  const response = await fetch('/api/pdf/extract', {
    method: 'POST', headers: { 'Content-Type': 'application/pdf' }, body: file,
  })
  return readResponse<PdfDocument>(response)
}

export async function sendChat(messages: Message[], pages: PdfPage[], allowPdfFallback: boolean): Promise<ChatReply> {
  const response = await fetch('/api/chat', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages, pages, allow_pdf_fallback: allowPdfFallback }),
  })
  return readResponse<ChatReply>(response)
}
