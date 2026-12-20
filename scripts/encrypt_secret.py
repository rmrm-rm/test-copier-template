"""標準入力の値を GitHub Actions の secret 登録用に暗号化する。

GitHub の Secrets API は、リポジトリの公開鍵で暗号化した値（libsodium の sealed box）しか受け付けない。
"""

import base64
import sys

from nacl.public import PublicKey, SealedBox


def encrypt(public_key: str, value: bytes) -> str:
    box = SealedBox(PublicKey(base64.b64decode(public_key)))
    return base64.b64encode(box.encrypt(value)).decode()


if __name__ == "__main__":
    print(encrypt(sys.argv[1], sys.stdin.buffer.read()))
