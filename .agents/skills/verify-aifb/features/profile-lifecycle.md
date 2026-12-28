# Profile lifecycle

## Sub-features
Create (blank or from device template), list, show, static consistency
check, live check, delete (files + keyring entry).

## How to get to it (user POV)
CLI `aifb profile ...`, Web UI card wall, API `/profiles`, MCP
`profile_create/profile_list/profile_check`.

## Driving it with the harness
`scripts/verify.sh` covers create-from-template → list → static check →
API sees it → delete → gone. Manual: `AIFB_HOME=$(mktemp -d) aifb profile
create demo --template linux-desktop-sg`, then `aifb profile check demo`.

## Gotchas
- Always isolate `AIFB_HOME`; verification must never touch the real store.
- First create may download fingerprint model data; a network cut mid-
  download must retry, not leave a half-created profile. Create/delete
  roll back on failure.
- Delete of a running profile must refuse or stop it first, never orphan
  a browser on a deleted directory.
