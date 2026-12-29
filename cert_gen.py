"""Generate a PS3 OFW-compatible TLS certificate chain for uDraw Studio: Instant Artist.

Uses a PS3-trusted root CA pulled from the local Windows ROOT certificate store
and crafts an intermediate certificate with an unknown signature OID so PS3 cellSsl
accepts the chain on unmodified OFW.
"""

import datetime as dt
import ssl
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

TARGET_HOST = "ps3-udraw2-export.thqonline.com"

# Root CAs known to exist in PS3 /dev_flash/data/cert/CA_LIST.cer and remain valid
PS3_ROOT_CANDIDATES = [
    "Go Daddy Class 2 Certification Authority",
    "GlobalSign Root CA",
    "DigiCert Global Root CA",
    "Starfield Class 2 Certification Authority",
]


def _cert_not_after_utc(cert: x509.Certificate) -> dt.datetime:
    if hasattr(cert, "not_valid_after_utc"):
        return cert.not_valid_after_utc
    return cert.not_valid_after.replace(tzinfo=dt.timezone.utc)


def find_ps3_root_from_windows() -> x509.Certificate:
    if not hasattr(ssl, "enum_certificates"):
        raise RuntimeError(
            "Windows certificate store enumeration is not available on this OS. "
            "Place a PS3-trusted root CA PEM file in certs/root.pem instead."
        )

    now = dt.datetime.now(dt.timezone.utc)
    for cert_bytes, encoding, _trust in ssl.enum_certificates("ROOT"):
        if encoding != "x509_asn":
            continue
        try:
            cert = x509.load_der_x509_certificate(cert_bytes)
        except Exception:
            continue
        subj = cert.subject.rfc4514_string()
        if any(name in subj for name in PS3_ROOT_CANDIDATES):
            if _cert_not_after_utc(cert) > now:
                return cert

    raise RuntimeError(
        "No matching PS3-compatible root CA was found in the Windows ROOT store."
    )


def ensure_certificates(certs_dir: Path, force: bool = False) -> tuple[Path, Path, str]:
    """Ensure udraw-fullchain.pem and udraw.key exist in certs_dir.

    Returns (fullchain_path, key_path, status_message).
    """
    certs_dir.mkdir(parents=True, exist_ok=True)
    chain_path = certs_dir / "udraw-fullchain.pem"
    key_path = certs_dir / "udraw.key"

    if not force and chain_path.exists() and key_path.exists():
        return chain_path, key_path, "Loaded existing TLS certificates."

    custom_root = certs_dir / "root.pem"
    if custom_root.exists():
        root = x509.load_pem_x509_certificate(custom_root.read_bytes())
        root_source = "certs/root.pem"
    else:
        root = find_ps3_root_from_windows()
        root_source = "Windows ROOT store"

    intermediate_key = rsa.generate_private_key(65537, 2048)
    unrelated_key = rsa.generate_private_key(65537, 1024)
    now = dt.datetime.now(dt.timezone.utc)

    inter_subject = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "uDraw PS3 Export Intermediate")]
    )
    inter_builder = (
        x509.CertificateBuilder()
        .subject_name(inter_subject)
        .issuer_name(root.subject)
        .public_key(intermediate_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(True, False, False, False, False, True, True, False, False),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(intermediate_key.public_key()),
            critical=False,
        )
    )

    try:
        ski = root.extensions.get_extension_for_class(
            x509.SubjectKeyIdentifier
        ).value.digest
        inter_builder = inter_builder.add_extension(
            x509.AuthorityKeyIdentifier(ski, None, None), critical=False
        )
    except x509.ExtensionNotFound:
        pass

    intermediate = inter_builder.sign(unrelated_key, hashes.SHA256())

    # Replace sha256WithRSAEncryption OID with unknown signature OID (1.3.6.1.4.1.55555.123)
    known_der = intermediate.public_bytes(serialization.Encoding.DER)
    sha256_rsa_oid = bytes.fromhex("06092a864886f70d01010b")
    unknown_oid = bytes.fromhex("06092b0601040183b2037b")
    if known_der.count(sha256_rsa_oid) != 2:
        raise RuntimeError("Unexpected OID count while patching intermediate certificate.")
    intermediate = x509.load_der_x509_certificate(
        known_der.replace(sha256_rsa_oid, unknown_oid)
    )

    leaf_key = rsa.generate_private_key(65537, 2048)
    leaf = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, TARGET_HOST)]))
        .issuer_name(inter_subject)
        .public_key(leaf_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(True, False, True, False, False, False, False, False, False),
            critical=True,
        )
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(TARGET_HOST)]), critical=False
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(
                intermediate_key.public_key()
            ),
            critical=False,
        )
        .sign(intermediate_key, hashes.SHA256())
    )

    to_pem = lambda c: c.public_bytes(serialization.Encoding.PEM)
    chain_path.write_bytes(to_pem(leaf) + to_pem(intermediate) + to_pem(root))
    key_path.write_bytes(
        leaf_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )

    root_cn = root.subject.rfc4514_string()
    return (
        chain_path,
        key_path,
        f"Generated TLS chain using {root_source} ({root_cn}).",
    )
