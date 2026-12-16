import { invoiceFields, type CheckedInvoice, type Invoice } from './workflow'

export function InvoiceDetails({ value }: { value: Invoice | CheckedInvoice }) {
  const invoice = 'invoice' in value ? value.invoice : value
  const issues = 'invoice' in value ? value.issues : []
  const evidence = 'invoice' in value ? value.policy_evidence : undefined

  return <>
    <dl className="invoice-summary">
      {(Object.keys(invoiceFields) as (keyof Invoice)[]).map(field => (
        <div key={field}>
          <dt>{invoiceFields[field]}</dt>
          <dd>{invoice[field] || 'Missing'}</dd>
        </div>
      ))}
    </dl>
    {issues.length > 0 && <ul className="invoice-issues">
      {issues.map(issue => <li key={issue}>{issue}</li>)}
    </ul>}
    {evidence && <details>
      <summary>Policy evidence</summary>
      {evidence.length ? <ul>{evidence.map(passage => (
        <li key={passage.citation}><cite>{passage.citation}</cite><p>{passage.text}</p></li>
      ))}</ul> : <p>No matching passages.</p>}
    </details>}
  </>
}
