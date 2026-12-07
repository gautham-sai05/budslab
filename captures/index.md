# Capture index

Every capture referenced by the research docs is listed here.

`raw/` and `private/` are **gitignored** — HCI snoop logs contain all link traffic
including personal data. Only hand-reviewed sanitised captures live in `public/`.

| File | Date | Device | Method | What it shows |
|---|---|---|---|---|
| [`public/sdp/buds4_sdp_uuids_2026-12-07.txt`](public/sdp/buds4_sdp_uuids_2026-12-07.txt) | 2026-12-07 | OnePlus Buds 4 `88:92:CC:EF:90:33` | `bluetoothctl info` against the stored bond record | The 12 advertised SDP service UUIDs, including 3 vendor-specific ones. Class of Device. Pairing mode. |

## Naming convention

```
public/<area>/<device>_<what>_<YYYY-MM-DD>[_<variant>].<ext>
```

e.g. `public/rfcomm/buds4_anc_toggle_2026-12-08_anc-to-transparency.bin`

Each capture of a *user operation* must isolate a single change: toggle exactly one
setting, nothing else, so the differing bytes are attributable.
