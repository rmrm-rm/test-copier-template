import base64

from encrypt_secret import encrypt
from nacl.public import PrivateKey, SealedBox


def test_encrypted_value_can_be_decrypted_by_github() -> None:
    private_key = PrivateKey.generate()
    public_key = base64.b64encode(bytes(private_key.public_key)).decode()
    value = b"-----BEGIN KEY-----\nabc\n-----END KEY-----\n"

    encrypted = encrypt(public_key, value)

    assert SealedBox(private_key).decrypt(base64.b64decode(encrypted)) == value
