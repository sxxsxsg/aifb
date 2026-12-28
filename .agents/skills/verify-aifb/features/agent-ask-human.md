# AI agent + ask_human takeover

## Sub-features
Natural-language task in the profile browser (BYOK OpenAI-compatible
endpoint), step log, workflow record/replay, automatic pause on
password/captcha/payment pages with browser kept open, resume/stop.

## How to get to it (user POV)
CLI `aifb agent <profile> "task" [--save-as name]`, Web UI agent sidebar,
API `POST /profiles/{id}/agent` + `/resume` + `/stop`, MCP `agent_run`.

## Driving it with the harness
Needs a model endpoint key (`AIFB_LLM_API_KEY` or keyring ref); without
one this feature is verified-unreachable, state that plainly. With a
key: run a trivial task (open example.com, report title), then a task
that lands on a password field and confirm status `waiting_human`,
browser still open, resume and stop both work.

## Gotchas
- API keys never persist in the profile; check the profile directory
  after a run.
- Agent and manual Launch are mutually exclusive on one profile;
  concurrent starts must not share a browser directory.
- Element indices in snapshots must match the executed element after
  filtering (index-skew defect class).
