"""Secrets at rest, protected with Windows DPAPI for the current user.

A protected value reads ``dpapi:<base64>`` and only the same Windows user on
the same computer can turn it back into the secret. Other platforms (the
offline test runner on a developer machine) keep the value as it is, because
there is no user-bound store to use there.
"""
import base64
import os

PREFIX = "dpapi:"
_ENTROPY = b"SpeS local secret v1"
_CRYPTPROTECT_UI_FORBIDDEN = 0x1


def available() -> bool:
    return os.name == "nt"


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    def blob(raw):
        buffer = ctypes.create_string_buffer(raw, len(raw))
        return Blob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), buffer

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    function = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob), ctypes.c_void_p,
                         ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    function.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    source, source_buffer = blob(data)
    entropy, entropy_buffer = blob(_ENTROPY)
    result = Blob()
    if not function(ctypes.byref(source), None, ctypes.byref(entropy), None, None,
                    _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(result)):
        raise OSError(ctypes.get_last_error(), "DPAPI failed")
    try:
        return ctypes.string_at(result.pbData, result.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(result.pbData, ctypes.c_void_p))
        del source_buffer, entropy_buffer


def protect(secret: str) -> str:
    """Protected form of ``secret``; unchanged where DPAPI is not available."""
    if not secret or not available() or secret.startswith(PREFIX):
        return secret
    return PREFIX + base64.b64encode(_dpapi(secret.encode("utf-8"), True)).decode("ascii")


def reveal(value: str) -> str:
    """The secret behind ``value``; a plain (older) value is returned as it is."""
    if not isinstance(value, str) or not value.startswith(PREFIX):
        return value
    if not available():
        raise ValueError("Korunan anahtar yalnız Windows'ta açılabilir")
    try:
        raw = base64.b64decode(value[len(PREFIX):], validate=True)
    except ValueError as exc:
        raise ValueError("Korunan anahtar bozuk") from exc
    return _dpapi(raw, False).decode("utf-8")
