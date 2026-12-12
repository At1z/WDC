"""WdC Lab 4 - wlasna implementacja SHA-256 (FIPS 180-4).

Uzycie:
    python3 sha256.py "tekst"      # skrot podanego tekstu (UTF-8)
    python3 sha256.py -f plik      # skrot zawartosci pliku
"""
import struct
import sys

MASK = 0xFFFFFFFF  # arytmetyka modulo 2^32

# czesci ulamkowe pierwiastkow kwadratowych z 8 pierwszych liczb pierwszych
H0 = (
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
    0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
)

# czesci ulamkowe pierwiastkow szesciennych z 64 pierwszych liczb pierwszych
K = (
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
)


def rotr(x: int, n: int) -> int:
    """Rotacja w prawo slowa 32-bitowego."""
    return ((x >> n) | (x << (32 - n))) & MASK


def pad(message: bytes) -> bytes:
    """Dopelnienie: bit 1, zera, dlugosc wiadomosci w bitach na 64 bitach."""
    bit_len = len(message) * 8
    if bit_len >= 1 << 64:
        raise ValueError("SHA-256 przyjmuje wiadomosci krotsze niz 2^64 bitow")
    zeros = (55 - len(message)) % 64
    return message + b"\x80" + b"\x00" * zeros + struct.pack(">Q", bit_len)


def compress(state: tuple, block: bytes) -> tuple:
    """Funkcja kompresji dla jednego bloku 512-bitowego."""
    # rozszerzenie 16 slow bloku do 64 slow
    w = list(struct.unpack(">16I", block))
    for t in range(16, 64):
        s0 = rotr(w[t - 15], 7) ^ rotr(w[t - 15], 18) ^ (w[t - 15] >> 3)
        s1 = rotr(w[t - 2], 17) ^ rotr(w[t - 2], 19) ^ (w[t - 2] >> 10)
        w.append((w[t - 16] + s0 + w[t - 7] + s1) & MASK)

    a, b, c, d, e, f, g, h = state
    for t in range(64):
        S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)
        ch = (e & f) ^ (~e & g)
        t1 = (h + S1 + ch + K[t] + w[t]) & MASK
        S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)
        maj = (a & b) ^ (a & c) ^ (b & c)
        t2 = (S0 + maj) & MASK
        a, b, c, d, e, f, g, h = (t1 + t2) & MASK, a, b, c, (d + t1) & MASK, e, f, g

    return tuple((x + y) & MASK for x, y in zip(state, (a, b, c, d, e, f, g, h)))


def sha256(message: bytes) -> bytes:
    """Skrot SHA-256 (32 bajty)."""
    data = pad(message)
    state = H0
    for i in range(0, len(data), 64):
        state = compress(state, data[i:i + 64])
    return struct.pack(">8I", *state)


def sha256_hex(message: bytes) -> str:
    return sha256(message).hex()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "-f":
        with open(sys.argv[2], "rb") as fh:
            print(sha256_hex(fh.read()))
    elif len(sys.argv) == 2:
        print(sha256_hex(sys.argv[1].encode("utf-8")))
    else:
        sys.exit(__doc__)
