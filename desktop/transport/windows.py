"""Windows RFCOMM transport for BudsLab (SCAFFOLD — not tested on Windows here).

Python's `socket` module exposes AF_BLUETOOTH/RFCOMM only on Linux (BlueZ). On
Windows the Microsoft Bluetooth stack uses Winsock `AF_BTH` (= 32) with
`BTHPROTO_RFCOMM` (= 3) and a `SOCKADDR_BTH` giving the remote BD_ADDR and the
RFCOMM server channel in the `port` field. Python has no built-in wrapper, so
this uses ctypes over ws2_32.

Status: written from the documented Winsock BTH API; **untested on Windows in
this environment**. Validate on a real Windows host before relying on it. The
address is a 48-bit integer (little-endian of the MAC); the channel is the
RFCOMM server channel (15 for the vendor "enco link" service).

Reference: Microsoft "Bluetooth and Winsock" / SOCKADDR_BTH / AF_BTH docs.
"""
from __future__ import annotations
import socket as _socket
import sys


def _mac_to_int(mac: str) -> int:
    parts = [int(x, 16) for x in mac.split(":")]
    v = 0
    for b in parts:               # most-significant first
        v = (v << 8) | b
    return v


def connect(mac: str, channel: int = 15, timeout: float = 12.0):
    """Return a connected socket-like object to the RFCOMM channel on Windows."""
    if not sys.platform.startswith("win"):
        raise RuntimeError("windows transport invoked on a non-Windows host")

    import ctypes
    from ctypes import wintypes

    AF_BTH = 32
    SOCK_STREAM = 1
    BTHPROTO_RFCOMM = 3

    ws2 = ctypes.WinDLL("ws2_32", use_last_error=True)

    class WSADATA(ctypes.Structure):
        _fields_ = [("wVersion", wintypes.WORD), ("wHighVersion", wintypes.WORD),
                    ("szDescription", ctypes.c_char * 257), ("szSystemStatus", ctypes.c_char * 129),
                    ("iMaxSockets", ctypes.c_ushort), ("iMaxUdpDg", ctypes.c_ushort),
                    ("lpVendorInfo", ctypes.c_char_p)]

    class SOCKADDR_BTH(ctypes.Structure):
        _fields_ = [("addressFamily", ctypes.c_ushort),
                    ("btAddr", ctypes.c_ulonglong),   # BTH_ADDR
                    ("serviceClassId", ctypes.c_byte * 16),  # GUID (zeroed → use port)
                    ("port", ctypes.c_ulong)]

    wsadata = WSADATA()
    if ws2.WSAStartup(0x0202, ctypes.byref(wsadata)) != 0:
        raise OSError("WSAStartup failed")

    s = ws2.socket(AF_BTH, SOCK_STREAM, BTHPROTO_RFCOMM)
    if s == ctypes.c_void_p(-1).value or s == 0xFFFFFFFF:
        raise OSError(f"socket() failed: {ctypes.get_last_error()}")

    sa = SOCKADDR_BTH()
    sa.addressFamily = AF_BTH
    sa.btAddr = _mac_to_int(mac)
    sa.port = channel
    rc = ws2.connect(s, ctypes.byref(sa), ctypes.sizeof(sa))
    if rc != 0:
        err = ctypes.get_last_error()
        ws2.closesocket(s)
        raise OSError(f"connect() failed (WSA {err}) — is the device paired in Windows?")

    # Wrap the raw winsock handle in a Python socket for recv/send/close.
    return _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM, 0, fileno=s)  # see note
    # NOTE: fileno-wrapping a winsock handle as AF_INET is a convenience that works
    # for send/recv on CPython/Windows in practice but is not guaranteed; a robust
    # build should send/recv via ws2.send/ws2.recv directly. Validate on-device.
