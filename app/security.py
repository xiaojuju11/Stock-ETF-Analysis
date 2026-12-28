"""Per-database local secrets and a loopback TLS certificate."""

import ipaddress
import json
import os
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


def private_dir(path):
    folder = path.parent / ".private" / path.name
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def write_secret(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(data)


def cipher(path, create=False):
    key = private_dir(path) / "preferences.key"
    if create and not key.exists():
        write_secret(key, Fernet.generate_key())
    if not key.exists():
        raise ValueError("缺少偏好密钥，请找回与此库配套的 preferences.key")
    return Fernet(key.read_bytes())


def seal(box, key, value):
    data = json.dumps([key, value], ensure_ascii=False).encode()
    return "enc:" + box.encrypt(data).decode()


def unseal(box, key, value):
    try:
        field, result = json.loads(box.decrypt(value[4:].encode()))
        if field == key:
            return result
    except (InvalidToken, ValueError):
        pass
    raise ValueError("偏好密钥不匹配或密文已损坏")


def tls_files(path):
    folder = private_dir(path)
    cert, key = folder / "localhost.pem", folder / "localhost.key"
    now = datetime.now(timezone.utc)
    if key.exists() and cert.exists():
        current = x509.load_pem_x509_certificate(cert.read_bytes())
        if current.not_valid_after_utc > now + timedelta(days=1):
            return cert, key
    if key.exists():
        private = serialization.load_pem_private_key(key.read_bytes(), password=None)
    else:
        private = ec.generate_private_key(ec.SECP256R1())
        write_secret(key, private.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption()))
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    leaf = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject)
            .public_key(private.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([
                x509.DNSName("localhost"),
                x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
            ]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(private, hashes.SHA256()))
    cert.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    return cert, key


def tls_info(path):
    """Return non-secret TLS certificate metadata for the security status view."""
    folder = path.parent / ".private" / path.name
    cert = folder / "localhost.pem"
    if not cert.exists():
        return {"exists": False}
    try:
        leaf = x509.load_pem_x509_certificate(cert.read_bytes())
        fp = leaf.fingerprint(hashes.SHA256()).hex().upper()
        formatted = ":".join(fp[i : i + 2] for i in range(0, min(len(fp), 32), 2))
        return {
            "exists": True,
            "subject": leaf.subject.rfc4514_string(),
            "not_before": leaf.not_valid_before_utc.isoformat(timespec="seconds"),
            "not_after": leaf.not_valid_after_utc.isoformat(timespec="seconds"),
            "fingerprint": formatted + "…",
            "algorithm": "EC SECP256R1 / SHA-256",
        }
    except Exception:  # noqa: BLE001 - report unreadable cert cleanly without crashing status view
        return {"exists": False}
