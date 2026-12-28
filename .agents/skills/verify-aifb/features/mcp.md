# MCP stdio interface

## Sub-features
Nine tools: profile_list/create/check, browser_launch/close, agent_run,
workflow_list/replay, sandbox_env. Hand-written minimal JSON-RPC, no
extra dependency.

## How to get to it (user POV)
`aifb mcp` over stdio, wired into Claude Code / Codex MCP config.

## Driving it with the harness
`scripts/verify.sh` sends initialize, a non-object request, then
`tools/call profile_list`; all must be answered and the server must
survive the malformed line.

## Gotchas
- Malformed input (non-object JSON, unknown method) must return an
  error, never crash the server.
- browser_launch through MCP keeps the same fail-closed egress check;
  no MCP-only bypass.
