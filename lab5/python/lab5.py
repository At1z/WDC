#!/usr/bin/env python3
"""Lab 5 - biblioteka 2: pyca/cryptography na OpenSSL FIPS Provider 3.1.2 (CMVP #4985)."""
import ctypes
import os
import sys
import time

from cryptography.hazmat.primitives import hashes, padding, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding as apad, rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

KEYS = "keys"

# ta sama libcrypto, której używa cryptography
_c = ctypes.CDLL("libcrypto.so.3")


def fips_enabled():
    return bool(_c.OSSL_PROVIDER_available(None, b"fips")
                and _c.EVP_default_properties_is_fips_enabled(None))


def random(n):
    """Losowość z DRBG modułu FIPS (os.urandom ominąłby moduł)."""
    buf = ctypes.create_string_buffer(n)
    if _c.RAND_bytes(buf, n) != 1:
        raise RuntimeError("RAND_bytes")
    return buf.raw


def read(path):
    with open(path, "rb") as f:
        return f.read()


def write(path, data, mode=0o600):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode), "wb") as f:
        f.write(data)


# ---------- klucze ----------

def save_pair(name, priv):
    write(f"{KEYS}/{name}_priv.pem", priv.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption()))
    write(f"{KEYS}/{name}_pub.pem", priv.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))


def load_priv(name):
    return serialization.load_pem_private_key(read(f"{KEYS}/{name}_priv.pem"), None)


def load_pub(name):
    return serialization.load_pem_public_key(read(f"{KEYS}/{name}_pub.pem"))


def load_aes():
    return read(f"{KEYS}/aes.key")


def keygen():
    os.makedirs(KEYS, mode=0o700, exist_ok=True)
    write(f"{KEYS}/aes.key", random(32))
    for name in ("rsa", "sig"):  # osobne pary do szyfrowania i podpisu
        save_pair(name, rsa.generate_private_key(public_exponent=65537, key_size=3072))
    save_pair("ec", ec.generate_private_key(ec.SECP256R1()))


# ---------- symetryczne ----------

def gcm_enc(key, data):  # nonce(12) || szyfrogram || tag(16)
    nonce = random(12)
    return nonce + AESGCM(key).encrypt(nonce, data, None)


def gcm_dec(key, blob):
    return AESGCM(key).decrypt(blob[:12], blob[12:], None)


def cbc_enc(key, data):  # iv(16) || szyfrogram (PKCS#7); brak ochrony integralności
    iv = random(16)
    p = padding.PKCS7(128).padder()
    e = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return iv + e.update(p.update(data) + p.finalize()) + e.finalize()


def cbc_dec(key, blob):
    d = Cipher(algorithms.AES(key), modes.CBC(blob[:16])).decryptor()
    u = padding.PKCS7(128).unpadder()
    return u.update(d.update(blob[16:]) + d.finalize()) + u.finalize()


# ---------- asymetryczne (hybrydowo) ----------

def oaep():
    return apad.OAEP(mgf=apad.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def rsa_enc(pub, data):  # RSA-OAEP(klucz AES)(384) || GCM(dane)
    k = random(32)
    return pub.encrypt(k, oaep()) + gcm_enc(k, data)


def rsa_dec(priv, blob):
    n = priv.key_size // 8
    return gcm_dec(priv.decrypt(blob[:n], oaep()), blob[n:])


def derive(shared):
    # uwaga: HKDF w cryptography 41 to kod Pythona na HMAC z modułu
    return HKDF(hashes.SHA256(), 32, None, b"wdc-lab5 ecdh").derive(shared)


def ec_enc(pub, data):  # efemeryczny klucz publiczny(65) || GCM(dane)
    eph = ec.generate_private_key(ec.SECP256R1())
    point = eph.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return point + gcm_enc(derive(eph.exchange(ec.ECDH(), pub)), data)


def ec_dec(priv, blob):
    eph = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), blob[:65])
    return gcm_dec(derive(priv.exchange(ec.ECDH(), eph)), blob[65:])


# ---------- skróty i podpis ----------

def digest(alg, data):
    h = hashes.Hash(alg)
    h.update(data)
    return h.finalize()


def pss():
    return apad.PSS(mgf=apad.MGF1(hashes.SHA256()), salt_length=32)


def sign(priv, data):
    return priv.sign(data, pss(), hashes.SHA256())


def verify(pub, data, sig):
    pub.verify(sig, data, pss(), hashes.SHA256())  # wyjątek, gdy zły


# ---------- pomiary ----------

def measure(f):
    start, n = time.perf_counter(), 0
    while time.perf_counter() - start < 1:
        f()
        n += 1
    return n / (time.perf_counter() - start)


def bench():
    mib = 16
    data, key, small = random(mib << 20), random(32), random(32)
    g, c = gcm_enc(key, data), cbc_enc(key, data)

    def bulk(name, f):
        print(f"{name:<18} {measure(f) * mib:9.0f} MiB/s")

    def op(name, f):
        print(f"{name:<18} {measure(f):9.0f} op/s")

    bulk("AES-GCM szyfr.", lambda: gcm_enc(key, data))
    bulk("AES-GCM deszyfr.", lambda: gcm_dec(key, g))
    bulk("AES-CBC szyfr.", lambda: cbc_enc(key, data))
    bulk("AES-CBC deszyfr.", lambda: cbc_dec(key, c))
    bulk("SHA-256", lambda: digest(hashes.SHA256(), data))
    bulk("SHA3-256", lambda: digest(hashes.SHA3_256(), data))

    rk, sk, ek = load_priv("rsa"), load_priv("sig"), load_priv("ec")
    rp, sp, ep = rk.public_key(), sk.public_key(), ek.public_key()
    r, e, s = rsa_enc(rp, small), ec_enc(ep, small), sign(sk, small)
    op("RSA-OAEP szyfr.", lambda: rsa_enc(rp, small))
    op("RSA-OAEP deszyfr.", lambda: rsa_dec(rk, r))
    op("ECDH szyfr.", lambda: ec_enc(ep, small))
    op("ECDH deszyfr.", lambda: ec_dec(ek, e))
    op("RSA-PSS podpis", lambda: sign(sk, small))
    op("RSA-PSS weryf.", lambda: verify(sp, small, s))


USAGE = """użycie:
  keygen
  encrypt|decrypt gcm|cbc|rsa|ecdh WEJŚCIE WYJŚCIE
  hash PLIK
  sign PLIK PODPIS
  verify PLIK PODPIS
  bench"""

ENC = {"gcm": lambda d: gcm_enc(load_aes(), d), "cbc": lambda d: cbc_enc(load_aes(), d),
       "rsa": lambda d: rsa_enc(load_pub("rsa"), d), "ecdh": lambda d: ec_enc(load_pub("ec"), d)}
DEC = {"gcm": lambda d: gcm_dec(load_aes(), d), "cbc": lambda d: cbc_dec(load_aes(), d),
       "rsa": lambda d: rsa_dec(load_priv("rsa"), d), "ecdh": lambda d: ec_dec(load_priv("ec"), d)}


def main(a):
    if not fips_enabled():
        sys.exit("błąd: tryb FIPS 140-3 jest wyłączony (najpierw: source env.sh)")
    match a:
        case ["keygen"]:
            keygen()
        case ["encrypt" | "decrypt" as cmd, alg, src, dst] if alg in ENC:
            write(dst, (ENC if cmd == "encrypt" else DEC)[alg](read(src)))
        case ["hash", path]:
            data = read(path)
            print("SHA-256 ", digest(hashes.SHA256(), data).hex())
            print("SHA3-256", digest(hashes.SHA3_256(), data).hex())
        case ["sign", path, sig]:
            write(sig, sign(load_priv("sig"), read(path)), 0o644)
        case ["verify", path, sig]:
            verify(load_pub("sig"), read(path), read(sig))
            print("podpis POPRAWNY")
        case ["bench"]:
            bench()
        case _:
            sys.exit(USAGE)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Exception as e:  # zły tag / padding / podpis
        sys.exit(f"błąd: {type(e).__name__} {e}")
