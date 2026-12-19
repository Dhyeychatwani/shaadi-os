# SHAADI OS: Your wedding's brain, from seating plans to last-minute chaos

## Problem
Indian weddings run on WhatsApp and memory. Seating a few hundred guests means juggling family politics, elders who need a draft-free spot, and wheelchair access. Worse, one late change (a delayed baraat, a vendor running late) silently breaks the rest of the day's schedule and nobody sees it until it is too late.

## What we built
Core principle: the LLM may only parse and explain. Every seating and scheduling decision is deterministic code.

**Seating:** guests, tables and constraints. Hard rules: capacity, wheelchair guests at the accessible table, must-not-sit-together. Soft goals: families together, elders at the draft-free table. A greedy start plus local search produces the plan, with plain-language explanations for wishes that could not be met. Late RSVPs are handled with minimal moves. A Hinglish RSVP parser, a seating editor with live validation (a violation turns red and Save is disabled), and a 400-guest benchmark are included.

**Ripple (live ops):** type a change in English or Hinglish. A dependency-graph scheduler (vendor no double-booking, fixed muhurat, deadlines) produces up to 3 options, a conflict report, slack and critical path, what-if breaking points and a risk radar. Approving a change is an exactly-once conditional write. A Step Functions workflow then notifies vendors by email, waits 60s, checks confirmations, and escalates (with vendor backups) if someone has not confirmed. Vendors confirm on a one-tap page.

## Where AWS fits
- **AWS Amplify Hosting:** React + Vite frontend.
- **Amazon API Gateway (HTTP API):** REST endpoints.
- **AWS Lambda (Python 3.12):** seating solver, scheduler, parser, approve, notify, vendor confirm, risks.
- **Amazon DynamoDB:** single-table store for guests, tables, schedule, vendors and outbox.
- **AWS Step Functions (2 workflows):** seating (Validate, Solve, Explain, Save) and Ripple (Notify, Wait 60s, Check, Escalate).
- **Amazon SNS:** email notifications.
- **AWS SAM / CloudFormation:** the whole backend is infrastructure as code.
- **Amazon CloudWatch:** logs and execution history.

## AI tools used
Claude was used as a coding and architecture mentor (code, tests and patches). ChatGPT was used to brainstorm feature ideas. Product decisions, testing, debugging and deployment were done by me.

## Bedrock (honest status)
A Bedrock (Amazon Nova) parser is wired behind a feature flag (`USE_BEDROCK`). In our AWS account every Converse call, across Nova Micro, Lite, Pro and Nova 2 Lite in ap-southeast-2, failed with `ValidationException: Operation not allowed`. So the live app uses the deterministic keyword/Hinglish parser, and no LLM runs in the deployed product. We do not claim otherwise.

## Limitations
- Demo emails all go to one inbox.
- No authentication.
- Risk radar is time-based only; it has no venue-distance data.
- Single demo wedding.
