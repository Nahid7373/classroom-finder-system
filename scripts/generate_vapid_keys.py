import argparse
from base64 import urlsafe_b64encode
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def main():
    parser = argparse.ArgumentParser(
        description="Generate browser push keys for Classroom Finder."
    )
    parser.add_argument(
        "--output",
        default="instance/vapid_private.pem",
        help="Path for the private PEM key (default: instance/vapid_private.pem).",
    )
    args = parser.parse_args()
    private_key_path = Path(args.output)
    if private_key_path.exists():
        parser.error(
            f"Refusing to overwrite existing key: {private_key_path}"
        )

    private_key_path.parent.mkdir(parents=True, exist_ok=True)
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_key_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    public_key = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    encoded_public_key = urlsafe_b64encode(public_key).rstrip(b"=").decode(
        "ascii"
    )

    print(f"Private key saved to: {private_key_path.resolve()}")
    print(f"VAPID_PUBLIC_KEY={encoded_public_key}")
    print(
        "Set VAPID_PRIVATE_KEY to the private key path and "
        "VAPID_SUBJECT to a maintainer mailto address."
    )


if __name__ == "__main__":
    main()
