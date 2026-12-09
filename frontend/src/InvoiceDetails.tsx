import { invoiceFields, type CheckedInvoice, type Invoice } from './workflow'

export function InvoiceDetails({ value }: { value: Invoice | CheckedInvoice }) {
  const invoice = 'invoice' in value ? value.invoice : value
  const issues = 'invoice' in value ? value.issues : []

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
  </>
}
