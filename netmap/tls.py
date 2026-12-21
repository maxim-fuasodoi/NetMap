# Сертификат для локального запуска

import ipaddress
import os
import ssl
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def save_private(path: Path, content: bytes) -> None:
    with path.open("wb") as stream:
        os.chmod(path, 0o600)
        stream.write(content)


def certificate_files(directory: Path, cert: str, key: str) -> tuple[Path, Path]:
    if not cert and not key:
        return local_certificate(directory)
    if not cert or not key or not Path(cert).is_file() or not Path(key).is_file():
        raise ValueError("Укажите оба файла: NETMAP_TLS_CERT и NETMAP_TLS_KEY.")
    return Path(cert), Path(key)


def fingerprint(certificate: Path) -> str:
    cert = x509.load_pem_x509_certificate(certificate.read_bytes())
    return cert.fingerprint(hashes.SHA256()).hex(":").upper()


def local_context(certificate: Path) -> ssl.SSLContext:
    context = ssl.create_default_context(cafile=str(certificate))
    context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    return context


def local_certificate(directory: Path) -> tuple[Path, Path]:
    certificate = directory / "localhost.crt"
    private = directory / "localhost.key"
    now = datetime.now(UTC)
    if private.exists() and certificate.exists():
        existing = x509.load_pem_x509_certificate(certificate.read_bytes())
        if existing.not_valid_after_utc > now + timedelta(days=7):
            return certificate, private

    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    names = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=180))
        .add_extension(x509.SubjectAlternativeName(names), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    save_private(
        private,
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
    )
    certificate.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return certificate, private
