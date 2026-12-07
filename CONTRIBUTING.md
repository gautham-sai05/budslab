# Contributing to BudsLab

## The one rule that matters

**A finding without a capture is not a finding.** If you add a row to
`docs/BLUETOOTH_PROTOCOL.md` or `protocol/registry.yaml`, it must reference a file in
`captures/public/` that shows the bytes. PRs that add guessed opcodes will be closed,
however plausible the guess.

## Confidence labels

Tag every claim:

| Label | Means |
|---|---|
| `VERIFIED` | Reproduced on physical Buds 4 hardware by the contributor. |
| `IMPLEMENTABLE` | Interface verified, implementation understood, not yet built. |
| `EXPERIMENTAL` | Evidence exists; physical verification incomplete. |
| `THEORETICAL` | Plausible, insufficient evidence. Includes anything inferred from another earbud model. |
| `HARDWARE-LIMITED` | Needs hardware the device does not have. |
| `FIRMWARE-LOCKED` | Needs firmware modification or an inaccessible firmware interface. |
| `UNSUPPORTED` | No viable implementation identified. |

Cross-model findings (OnePlus Buds 3, Oppo Enco, other vendors) are `THEORETICAL`
until captured on Buds 4. Different firmware, often different silicon.

## Don't conflate these

Reviewers will check:

- **BLE vs Bluetooth Classic.** GATT characteristics and RFCOMM channels are not interchangeable.
- **A2DP vs HFP.** Music playback and call audio are separate transports with separate
  codecs and separate DSP configurations. An LHDC finding says nothing about call quality.
- **Phone-side DSP vs earbud-side DSP.** The phone cannot retroactively improve a
  microphone signal that the earbud already processed and compressed before transmitting it.

## Submitting an experiment

Add an `EXP-NNNN` entry to `docs/EXPERIMENT_LOG.md` with: date, buds firmware version,
phone model and Android build, companion app version, test conditions, method,
observations, conclusion, confidence, and the path to raw data. Negative results are
valuable — log them so nobody repeats the work.

## Captures and privacy

Never commit `captures/raw/` or `captures/private/`. HCI snoop logs contain everything
that crossed the Bluetooth link. Before promoting a capture to `captures/public/`,
read it and strip anything personal: contact names, phone numbers, notification text,
MAC addresses of devices other than the test hardware.

Do not commit APKs, firmware images, or decompiled proprietary source.

## Code

- Python 3.14, stdlib plus `bleak`/`numpy`/`scipy`. Type hints, no bare `except`.
- Kotlin: Compose, Material 3, coroutines/Flow. Modular Gradle.
- Protocol opcodes live only in `protocol/registry.yaml`. Never hand-duplicate them
  into the Android app — they are generated.
- Tests that need no hardware go in `tests/` and must pass in CI.

## Device safety

No PR may flash firmware, write to device partitions, or factory-reset hardware as part
of a test. Destructive operations require explicit, informed opt-in from the device owner
and a documented recovery procedure proven to work first.
