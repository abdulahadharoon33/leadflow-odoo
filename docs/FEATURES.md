# Source scope

Opt-in policy-based qualification, linked quotation-to-won automation, managed
follow-up activities with deadlines/escalation/completion, queued email templates,
separate CSRF-protected product RFQs and reviewed CRM/quotation creation are authored.
Native website checkout, payment providers, tax calculation, product slugs,
metadata, canonical routes and redirects remain under Odoo website_sale.
No alternative checkout or fake payment-success controller is introduced.

Create policies and assign them to leads, select an interested product and an
assigned salesperson, then evaluate. Enable queued emails explicitly; Compose
routes SMTP to Mailpit. The product page adds a separate Request a quotation link.
Review requests internally and create native quotations before responding.
Native sale and invoice print templates remain available. Native quotation email
flows can be used alongside the supplied follow-up and confirmation templates.

Proposed criteria and timing are configurable. RFQ quantity defaults to a template's
first variant; a customer-facing variant selector and distributed rate limiting
are not included. Token/CSRF/honeypot controls reduce duplicate/spam submissions
but are not a comprehensive public production anti-abuse service. Automatic RFQ
sales-team email notification and repeated quotation reminder plans remain native
configuration/manual review boundaries. No unsupported client attribution is made.
No installation, browser test, mail delivery or native checkout test was run.

```mermaid
flowchart LR
 PublishedProduct --> SeparateRFQ --> InternalReview --> CRMLead --> Quotation
 PublishedProduct --> NativeCart --> NativeCheckout --> NativePayment --> Sale
 ConfirmedLinkedSale --> OptionalWon
 LeadPolicy --> FollowupActivity --> Completion
 FollowupActivity --> OptionalEscalation
```
