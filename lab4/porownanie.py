"""WdC Lab 4 - czas generowania skrotu: wlasna implementacja vs hashlib."""
import hashlib
import platform
import ssl
import statistics
import timeit

from sha256 import sha256

SIZES = (11, 64, 1024, 10 * 1024, 100 * 1024, 1024 * 1024)
REPEATS = 7


def measure(func, data: bytes) -> float:
    """Mediana czasu jednego skrotu w sekundach."""
    timer = timeit.Timer(lambda: func(data))
    number, _ = timer.autorange()
    return statistics.median(timer.repeat(REPEATS, number)) / number


def library(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


if __name__ == "__main__":
    print(f"Python {platform.python_version()}, {ssl.OPENSSL_VERSION}")
    print(f"Mediana z {REPEATS} serii pomiarow, czas jednego skrotu\n")
    print(f"{'bajty':>9} {'wlasna [us]':>14} {'hashlib [us]':>14} {'ile razy wolniej':>18}")
    for size in SIZES:
        data = bytes(range(256)) * (size // 256) + bytes(range(size % 256))
        assert sha256(data) == library(data), "rozne skroty!"
        own, lib = measure(sha256, data), measure(library, data)
        print(f"{size:>9} {own * 1e6:>14.2f} {lib * 1e6:>14.3f} {own / lib:>18.0f}")
