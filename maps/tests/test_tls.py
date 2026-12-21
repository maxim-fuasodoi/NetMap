# Сертификат локального сервера

import ssl

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes

from netmap.tls import certificate_files, fingerprint, local_context


def test_local_certificate_is_reused_and_verifiable(tmp_path):
    pair = certificate_files(tmp_path, "", "")
    cert, key = pair
    old = fingerprint(cert)
    assert certificate_files(tmp_path, "", "") == pair
    assert certificate_files(tmp_path, str(cert), str(key)) == pair
    parsed = x509.load_pem_x509_certificate(cert.read_bytes())
    assert parsed.fingerprint(hashes.SHA256()).hex(":").upper() == old
    names = parsed.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert {str(name.value) for name in names} == {"localhost", "127.0.0.1"}
    assert not parsed.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    context = local_context(cert)
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    context.load_cert_chain(cert, key)


def test_custom_certificate_needs_both_files(tmp_path):
    cert, key = certificate_files(tmp_path, "", "")
    with pytest.raises(ValueError, match="NETMAP_TLS_KEY"):
        certificate_files(tmp_path, str(cert), "")
    with pytest.raises(ValueError, match="NETMAP_TLS_CERT"):
        certificate_files(tmp_path, "missing.crt", str(key))
