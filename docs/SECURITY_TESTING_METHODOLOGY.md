# Security Testing Methodology

How BudsLab conducts security research on the OnePlus Buds 4, the charging case, the
`com.oplus.melody` companion app and the enco-link protocol. This is the process contract;
specific findings live in the private `research/security/` tree (gitignored), never here.

This project is authorized security research on the owner's own device and own copy of the
companion app. Everything below is bounded, reversible and non-destructive by construction.

## 1. Principles

1. **Static and passive first.** Resolve every question that can be answered by reading code,
   SDP records, existing captures or decompiled classes before considering any active test.
2. **Read-only by default.** Opening an RFCOMM channel and `recv()`-ing, or observing the link
   while the owner drives the stock app, is read-only and needs no per-run approval. Writing
   bytes to the device is not read-only.
3. **One variable per experiment.** Change exactly one thing (one ANC toggle, one bud removed,
   one setting) so a byte-level diff is attributable. See `captures/index.md`.
4. **One connection at a time.** A second Bluetooth connection corrupts the primary capture and
   can confuse the device state machine. Physical-device experiments are serialized through the
   lead (main thread); parallel agents do static/doc work only.
5. **Evidence or it did not happen.** Every claim carries a confidence label and points to a
   capture file or source line. No label, no claim. (CLAUDE.md rules 1–2.)

## 2. Confidence vocabulary

Feature research: `VERIFIED | IMPLEMENTABLE | EXPERIMENTAL | THEORETICAL | HARDWARE-LIMITED |
FIRMWARE-DEPENDENT | UNSUPPORTED`.

Security findings: `CONFIRMED | STRONGLY SUPPORTED | SUSPECTED | THEORETICAL | FALSE POSITIVE |
NOT TESTED`. The word "zero-day" is never applied to an unverified anomaly.

## 3. The test gate (required before ANY active test)

A test touches the device only after all of the following are written down first:

- **Exact input** — the precise bytes or action, and why.
- **Expected response** — what a correct device should do.
- **Maximum test count** and **time limit** — small and bounded; no open-ended loops.
- **Recovery procedure** — see `RECOVERY_AND_SAFETY_PROCEDURES.md`; must be rehearsed in advance.
- **Persistence check** — a positive argument that the test cannot create persistent state.
- **Lead approval** — the lead approves physical-device experiments; the owner performs or
   consents to any physical action.

**Prohibited regardless of the gate:** firmware flashing/patching/modification, bootloader
changes, authentication-bypass attempts, persistence mechanisms, open-ended fuzzing or continuous
mutation campaigns, and any test against a device, account or service that is not ours.

**Stop immediately** if the device becomes unstable, overheats, repeatedly disconnects, or behaves
unexpectedly. Restore state, record what happened, and reassess before any further test.

## 4. Controlled malformed-input testing

Only ever as a small, pre-registered, bounded batch against our own device (e.g. "≤ N frames,
each a single well-formed link frame carrying one malformed packet field; read the response;
restore; total ≤ T seconds"). Never a fuzzer, never unattended. The host-side parser
(`EncoLinkReassembler`) must itself be correct first so that an oversized or mis-framed *response*
is attributed to the device only after the host is ruled out (this was the EXP-0010 lesson: a
suspected device defect was in fact a stale host parser).

## 5. Vulnerability verification pipeline

A suspected issue advances only by passing, in order: (1) initial observation, (2) affected-
component identification, (3) evidence collection, (4) reproducibility assessment, (5) impact
assessment, (6) alternative-explanation analysis, (7) independent review (a separate agent/pass
that tries to break the claim), (8) confidence classification. A finding that cannot survive
step 6 or 7 is downgraded or marked FALSE POSITIVE.

## 6. Disclosure

All security findings remain **private** in `research/security/` until the owner explicitly
authorizes a separate disclosure process. No vendor contact, no bounty submission, no public
posting is made by any agent on its own initiative. Scope research (which program, if any, would
cover the Buds 4) is desk research only — it never includes contacting a vendor or platform.

## 7. What may proceed without repeated approval

Repository analysis, local static analysis of files already on disk, reading existing captures,
decompiled-code inspection, documentation, web/desk research, and previously approved bounded
read-only experiments. Anything in the "stop-and-ask" list of `SECURITY.md` / CLAUDE.md does not.
