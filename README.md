# SHAADI OS

**Your wedding's brain, from seating plans to last-minute chaos.**

Built for the WeMakeDevs AWS "Winter Hacks" hackathon. Region: ap-southeast-2 (Sydney).

Live app: https://shaadi-os.amplify.app

## The problem

A winter wedding with hundreds of guests is a constraint puzzle that changes at the last minute.
Grandparents must be away from the draught, wheelchairs need accessible space, two uncles must
never share a table, and everyone wants the same warm tables. Then a family RSVPs late, or the
baraat arrives 90 minutes behind schedule, and every vendor's timing shifts.

## Design principle

**The LLM only parses and explains. Every seating and scheduling decision is deterministic code.**
A planner can trust the output because the same input always gives the same plan, and every
rule that could not be met is explained in plain words.

## What it does

### 1. Seating solver
- Guests plus constraints give a validated arrangement (greedy start plus local search, pure Python).
- Hard rules: table capacity, wheelchair guests at accessible tables, must-not-sit-together pairs.
- Soft goals: keep families together, put elders at the draft-free table.
- Where a wish cannot be met, the plan says why (for example: wheelchair access takes priority over a draft-free spot).
- **Late RSVP**: a family says yes at the last minute. The plan is adjusted with the fewest possible moves
  (existing guests move only if a hard rule forces it) and the moved guests are listed.
  The planner can type a sentence in English or Hinglish ("Malhotra family ke 5 log aur aa rahe hain, ek wheelchair par");
  a deterministic parser fills the form, the planner confirms, and the same endpoint runs.
- **Seating workflow**: the same solver can run as an AWS Step Functions workflow
  (Validate, check feasibility, Solve, Explain, Save). Impossible inputs end in a Fail state with the reason.
- Measured locally on synthetic data: 400 guests and 52 tables solved in about 1 second with 0 hard-rule violations
  (see backend/tests/bench_big.py).

### 2. Ripple live-ops manager
- The planner types a change in English or Hinglish, for example:
  "Baraat 30 minutes late hai. Photographer ko extra 15 minutes chahiye, but DJ has to finish by 11 PM."
- The system parses it, recomputes the whole day with a dependency-graph scheduler
  (no vendor double-booking, fixed muhurat start times, hard deadlines), and offers two options with trade-offs.
- Impossible conflicts are reported instead of hidden.
- **Spare time and critical path.** A backward pass over the dependency graph gives every event its slack
  (how much it can slip before a dependant, the same vendor's next job, a deadline or a fixed muhurat breaks).
  Zero slack means critical path.
- **"Protect the muhurat" option.** When a fixed-time event would start late, flexible events before it are trimmed
  (nearest first) and the day is re-planned. It is offered only when it changes the outcome.
- **How late can it be?** `/schedule/whatif` replays the day with one event 0-240 minutes late and reports the exact
  minute each rule first breaks. On the demo wedding the baraat can be 60 min late as planned, 90 min if flexible
  events are shortened, and the pheras muhurat first breaks at 91 min. Read-only: nothing is saved or sent.
- The planner approves. Only affected vendors get an email with a confirm link.
- A Step Functions workflow waits, checks confirmations, and escalates to the planner with only the vendors who have not confirmed.

## Architecture

![Architecture](docs/architecture.svg)
React (Vite) on AWS Amplify Hosting
        |
        v
API Gateway (HTTP API)
        |
        v
AWS Lambda (Python 3.12) ----> DynamoDB (single table, pay-per-request)
        |
        +--> Step Functions: SeatingMachine (Validate -> Solve -> Explain -> Save)
        |
        +--> Step Functions: RippleMachine (Notify -> Wait -> Check -> Escalate)
                    |
                    v
                 Amazon SNS (email) --> vendors and planner
                    ^
Vendor confirm page (GET/POST /v/{token}, served by Lambda)

## AWS services used

| Service | Role |
|---|---|
| AWS Amplify Hosting | Hosts the React frontend, rebuilds on every push to main |
| Amazon API Gateway (HTTP API) | Public REST API |
| AWS Lambda | All backend logic: solver, scheduler, parsers, workflow steps |
| Amazon DynamoDB | Single-table store for guests, tables, events, vendors, plans, runs |
| AWS Step Functions | Seating workflow and the vendor notify-wait-check-escalate workflow |
| Amazon SNS | Email notifications |
| AWS SAM / CloudFormation | Infrastructure as code (backend/template.yaml) |
| Amazon CloudWatch | Lambda logs and metrics |

## About Bedrock (honest status)

A Bedrock (Amazon Nova) parser is wired behind a feature switch (`USE_BEDROCK`) with a deterministic
keyword/Hinglish parser as the fallback. In our AWS account, Bedrock model invocation was blocked
("Operation not allowed"), so the live system runs the deterministic parser. The `parser` field
in the `/schedule/ripple` response always shows which parser actually ran.

## Known limitations (honest status)

- **Vendor email is a demo.** Vendors have no email addresses in the seed data and the SNS topic has a single
  subscriber (the planner), so every "vendor email" is delivered to that one inbox. The Email outbox panel shows
  exactly what each vendor would receive, and the confirm links are real.
- **No authentication.** The API is open and uses one demo wedding. Do not put real guest data in it.
- **Approvals are exactly-once.** `/schedule/ripple` returns a `base_version`; `/schedule/approve` rejects a preview
  made against an older schedule (HTTP 409) and uses a DynamoDB conditional write so a repeated or racing approval
  cannot shift the day twice.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | /seed | Reset and seed the demo wedding |
| GET | /wedding | Guests, tables, events, vendors, plans, runs, notifications |
| POST | /seating/solve | Solve seating directly |
| POST | /seating/solve-flow | Start the seating Step Functions workflow |
| GET | /seating/solve-flow/{id} | Workflow status and result |
| POST | /seating/rsvp | Late RSVP with minimal moves |
| POST | /seating/rsvp/parse | Parse a sentence into RSVP form fields |
| POST | /schedule/preview | Preview a schedule |
| POST | /schedule/ripple | Parse a change and produce two options |
| POST | /schedule/whatif | Read-only sweep: how late can an event run before each rule breaks, plus spare time per event |
| POST | /schedule/approve | Approve an option and start vendor notifications |
| GET, POST | /v/{token} | Vendor confirmation page |

## Repository layout
backend/ SAM template, Lambda functions, tests
frontend/ Vite + React app

## Run and deploy

Backend (needs AWS CLI, SAM CLI, Python 3.12):
cd backend
sam build
sam deploy --guided --parameter-overrides "NotifyEmail=your-email@example.com"

Confirm the SNS subscription email after the first deploy. Everything runs in ap-southeast-2.

Tests:
cd backend
python -m pip install pytest boto3 "moto[dynamodb]"
python -m pytest tests -q

Frontend:
cd frontend
npm install
npm run dev

Set `VITE_API_URL` in `frontend/.env` to your API URL. The app has a built-in fallback to the deployed API.
For hosting, connect the repo to AWS Amplify with root directory `frontend`.

## Also in the app

- **Seating editor**: move any guest to another table and every hard rule is re-checked instantly (`POST /seating/validate`). A broken rule is shown in red and the arrangement cannot be saved until it is fixed.
- **Risk radar**: `GET /schedule/risks` finds tight spots in today's plan before anything goes wrong: events with no or little spare time, and vendors with under 15 minutes between two jobs. It uses time only; there is no venue distance data.
- **Vendor backups**: when a vendor has not confirmed, the escalation email and the dashboard name their backup vendor.
- **Command-centre bar**: vendors confirmed, high and medium risks, last run status and seating penalty at a glance.

## Secrets

No secrets are stored in this repository. `frontend/.env` and `backend/samconfig.toml` are gitignored.
AWS credentials come from the local AWS CLI profile and are never committed.

## AI tools used

- **ChatGPT (OpenAI)** was used to brainstorm feature ideas.
- **Claude (Anthropic)** was used as a technical mentor and pair-programmer: architecture discussion,
  code and test drafting, debugging, and documentation.
- Product decisions, testing, deployment and verification were done by the author.
- No LLM makes seating or scheduling decisions at runtime.
