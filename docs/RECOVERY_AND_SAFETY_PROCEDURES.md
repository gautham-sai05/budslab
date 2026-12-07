# Recovery and Safety Procedures

What to do if an experiment leaves the OnePlus Buds 4, the charging case, the test phone
(OnePlus Nord 5 / CPH2707) or the workstation Bluetooth stack in a bad state. Read and rehearse
the relevant recovery **before** running any active test (this is a precondition of the test gate
in `SECURITY_TESTING_METHODOLOGY.md`).

All procedures here are reversible owner actions on owned equipment. None flashes firmware,
modifies partitions, or bypasses a protection.

## 0. First response to any anomaly

1. **Stop.** Send nothing further to the device. Close the RFCOMM socket.
2. **Observe, don't react destructively.** Note the exact last input, the time, and the symptom.
   Do not factory-reset or unpair reflexively — that discards diagnostic state and needs approval.
3. **Let it settle.** Most transient states (a stuck notification stream, a wedged channel) clear
   when the host disconnects and the buds idle. Give it 10–30 s untouched.
4. **Record** the event in `EXPERIMENT_LOG.md` (or the private register if security-relevant)
   before attempting recovery, so the trigger is preserved.

## 1. Buds unresponsive or stuck mode

- **Soft recovery:** place both buds in the case and close the lid for ~10 s, then reopen. This
  power-cycles the earbuds without any data loss or reset.
- **If still wrong:** leave them in the closed case for a few minutes (full idle/sleep), then
  reopen and let them reconnect to the phone normally.
- ANC/EQ or similar *setting* changes made during testing are normal device settings: restore
  them from the stock Melody app, or re-issue the verified `0x0404` ANC SET to the desired mode.
  (EXP-0009 confirmed these are fully reversible and also settable from the stock app.)

## 2. Bluetooth link wedged (workstation side)

- Disconnect at the host: `bluetoothctl disconnect 88:92:CC:EF:90:33`.
- If the controller itself is confused: `bluetoothctl power off` then `power on`, or
  `systemctl restart bluetooth` (host-side only; does not touch the buds).
- The bond is host-side state. **Removing the bond (`bluetoothctl remove …`) is a stop-and-ask
  action** — it forces re-pairing and is only done deliberately (e.g. probe P1), with owner
  consent, and re-paired afterward to restore the research setup.

## 3. Re-pairing the buds (if a bond was intentionally removed)

1. Put the buds in pairing mode (hold the case button per the owner's device, lid open).
2. Pair from the phone's Bluetooth settings (or `bluetoothctl` on the workstation) as normal.
3. Confirm the SDP vendor services still resolve (`tools/sdp_browse.py 88:92:CC:EF:90:33`) and
   battery telemetry reads correctly — this validates full recovery.

## 4. Phone (CPH2707) state

- Nothing in the approved scope modifies persistent Android settings. If HCI snoop logging was
  enabled for a capture, the owner may disable it afterward in Developer Options; it is a logging
  toggle, not a system modification.
- Clearing Melody app data, uninstalling/replacing apps, rooting, or unlocking the bootloader are
  all **stop-and-ask** actions and are not part of routine testing.

## 5. Captures and data hygiene during recovery

- Raw captures stay in `captures/raw/` (gitignored). Do not move a raw capture into a tracked
  path while recovering; sanitize by hand first.
- If an anomaly produced an oversized or malformed capture, keep it verbatim — it is evidence.
  Re-parse it with `EncoLinkReassembler` before concluding anything about the device, so a
  host-side parsing artifact is ruled out first.

## 6. Hard "never" list (no recovery needed because it is never done)

Firmware flashing/patching, modified-firmware installation, bootloader modification,
authentication bypass, disabling firmware protections, persistence mechanisms. These are outside
scope entirely (CLAUDE.md rule 6, `SECURITY.md`), so no recovery procedure for them exists or is
contemplated.

## 7. Escalation

If a state cannot be recovered by the steps above — e.g. a bud appears bricked, refuses to charge,
or will not re-pair after a full case power-cycle and re-pair attempt — stop all testing, document
everything, and raise it with the owner before any further action. Do not attempt a firmware-level
intervention to "fix" it.
