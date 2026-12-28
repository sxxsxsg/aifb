# CLI sandbox isolation

## Sub-features
Per-profile environment for Claude Code / Codex: isolated config dirs,
identity env (`AIFB_PROFILE`), secret stripping, same egress as browser.

## How to get to it (user POV)
CLI `aifb sandbox ...`, MCP `sandbox_env`.

## Driving it with the harness
Print the sandbox env for a template profile; assert config dirs point
inside the profile, `AIFB_API_TOKEN`/SSH agent vars are absent, and a
command run inside reports the profile's egress when a proxy is set.

## Gotchas
- Environment proxy variables (`NO_PROXY` etc.) must not bypass the
  profile egress.
- Windows isolation differs from POSIX; a Linux pass does not prove
  Windows. Mark per-OS coverage honestly.
