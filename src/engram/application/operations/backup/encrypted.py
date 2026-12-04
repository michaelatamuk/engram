"""Password-encrypted backup container: scrypt KDF plus AES-GCM."""

from __future__ import annotations

import secrets

from ....core.errors import EngramError

MAGIC = b"ENGRAM-ENC-1\n"
SALT_SIZE = 16
NONCE_SIZE = 12
SCRYPT_N = 2**14


def _aesgcm():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise EngramError(
            "encrypted backups need cryptography: pip install engram[crypto]"
        ) from exc
    return AESGCM


def _scrypt():
    try:
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    except ImportError as exc:
        raise EngramError(
            "encrypted backups need cryptography: pip install engram[crypto]"
        ) from exc
    return Scrypt


def is_encrypted(data: bytes) -> bool:
    return data.startswith(MAGIC)


def encrypt(data: bytes, password: str) -> bytes:
    if not password:
        raise EngramError("a backup password is required")
    salt = secrets.token_bytes(SALT_SIZE)
    nonce = secrets.token_bytes(NONCE_SIZE)
    key = _scrypt()(
        salt=salt,
        length=32,
        n=SCRYPT_N,
        r=8,
        p=1,
    ).derive(password.encode("utf-8"))
    header = MAGIC + salt + nonce
    ciphertext = _aesgcm()(key).encrypt(nonce, data, header)
    return header + ciphertext


def decrypt(data: bytes, password: str) -> bytes:
    if not is_encrypted(data):
        raise EngramError("this file is not an encrypted engram backup")
    if not password:
        raise EngramError("this backup is encrypted; a password is required")
    start = len(MAGIC)
    salt = data[start : start + SALT_SIZE]
    nonce = data[start + SALT_SIZE : start + SALT_SIZE + NONCE_SIZE]
    ciphertext = data[start + SALT_SIZE + NONCE_SIZE :]
    if len(salt) != SALT_SIZE or len(nonce) != NONCE_SIZE:
        raise EngramError("the encrypted backup is truncated")
    key = _scrypt()(
        salt=salt,
        length=32,
        n=SCRYPT_N,
        r=8,
        p=1,
    ).derive(password.encode("utf-8"))
    try:
        return _aesgcm()(key).decrypt(nonce, ciphertext, data[:start] + salt + nonce)
    except Exception as exc:  # noqa: BLE001 - InvalidTag has no stable import
        raise EngramError("wrong password or corrupted backup") from exc
