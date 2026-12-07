# Security Policy

## Scope

BudsLab is a research and interoperability project for Bluetooth earbuds the operator
owns. It performs non-destructive analysis: service discovery, traffic observation on
one's own link, and protocol implementation.

## Reporting a vulnerability in BudsLab itself

Open a GitHub issue for anything non-sensitive. For an issue that could harm users of
this software — for example a code path that could brick a device or leak a capture
containing personal data — please report it privately via GitHub's
"Report a vulnerability" (Security Advisories) rather than a public issue.

## Reporting a vulnerability in the OnePlus Buds 4 or its companion apps

If research here uncovers a genuine security flaw in the device or vendor software,
the project's position is **coordinated disclosure to the vendor first**. Do not open a
public issue containing an unreported, exploitable device vulnerability. Contact the
maintainers privately and we will handle vendor notification before publication.

## What this project will not do

- Redistribute firmware images, APKs, or decompiled proprietary source.
- Publish credentials, device keys, API tokens, or signing material.
- Publish raw HCI captures (they contain contacts, call metadata and notification text).
- Circumvent DRM or device security protections.
- Ship a firmware flashing path before the recovery mechanism is understood and tested.

## Handling captures

Bluetooth HCI snoop logs record the entire link. Treat every raw capture as personal
data: `captures/raw/` and `captures/private/` are gitignored and must stay that way.
Only hand-reviewed, sanitised captures belong in `captures/public/`.

## Device safety

Firmware flashing, partition writes and factory resets require explicit informed consent
from the device owner, and a recovery procedure that has been demonstrated to work.
A bricked earbud is not a recoverable research cost for most users.
