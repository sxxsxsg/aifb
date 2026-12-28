# Browser launch + fail-closed egress

## Sub-features
Launch/close per profile, headless modes (headed/virtual/headless),
egress probe before launch, expected-country enforcement, WebRTC leak
behavior, first-run engine/GeoIP downloads.

## How to get to it (user POV)
Web UI Launch/Close buttons, API `POST /profiles/{id}/launch|close`,
CLI `aifb browser-smoke <id>`, MCP `browser_launch/browser_close`.

## Driving it with the harness
`scripts/verify.sh --browser`: real launch of a template profile, then
the negative proof — a profile with a dead proxy (`socks5://127.0.0.1:9`)
and an expected country must be refused with a captured message.

## Gotchas
- A successful launch does not prove fail-closed; only the refusal does.
- Egress probe endpoints rate-limit (HTTP 429 seen in the wild); probe
  must fall back across endpoints and refuse only when all fail.
- Split-routing user networks (AI domains via one exit, web via another)
  make the probe see a different country than the identity: refusal is
  correct behavior, not a false positive. Report it as such.
- Default profile mode is headed; on a host with no DISPLAY the launch
  dies in the engine GPU probe (`no DISPLAY environment variable`).
  Verification there must pass `--native-headless` and report headed as
  unverified, not as a product failure.
- Cloud/headless hosts cannot prove real-GPU WebGL or headed behavior;
  mark unverified, real desktop required.
- Packaged builds: launch through the desktop shell, no console, empty
  caches. CLI-in-terminal with warm caches hides invalid-handle and
  first-download defects.
