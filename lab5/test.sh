#!/usr/bin/env bash
# Buduje program w Go i sprawdza oba programy, także nawzajem (Go <-> Python).
set -euo pipefail
cd "$(dirname "$0")"
source ./env.sh
mkdir -p out
(cd go && go build -o ../out/lab5-go .)
GO=out/lab5-go; PY="python3 python/lab5.py"
fail() { echo "FAIL: $*"; exit 1; }

echo "== moduły FIPS"
openssl list -providers
go version -m "$GO" | grep GOFIPS140
if openssl dgst -md5 dane.txt >/dev/null 2>&1; then fail "MD5 działa - to nie jest tryb FIPS"; fi
echo "OK: MD5 odrzucone"

$GO keygen
echo "== szyfrowanie (w tym krzyżowo)"
for alg in gcm cbc rsa ecdh; do
  for enc in "$GO" "$PY"; do
    $enc encrypt $alg dane.txt out/c.bin
    for dec in "$GO" "$PY"; do
      $dec decrypt $alg out/c.bin out/p.txt
      cmp dane.txt out/p.txt || fail "$alg $enc -> $dec"
    done
  done
  echo "OK: $alg"
done

echo "== skróty"
diff <($GO hash dane.txt) <($PY hash dane.txt) || fail "różne skróty"
$GO hash dane.txt

echo "== podpis (w tym krzyżowo)"
cp dane.txt out/zmienione.txt; echo x >> out/zmienione.txt
for s in "$GO" "$PY"; do
  $s sign dane.txt out/dane.sig
  for v in "$GO" "$PY"; do
    $v verify dane.txt out/dane.sig >/dev/null || fail "weryfikacja $s -> $v"
    if $v verify out/zmienione.txt out/dane.sig >/dev/null 2>&1; then fail "przyjęto zmieniony plik"; fi
  done
done
echo "OK: podpis"

echo "== zmieniony szyfrogram GCM"
$GO encrypt gcm dane.txt out/c.bin
printf 'X' >> out/c.bin
for d in "$GO" "$PY"; do
  if $d decrypt gcm out/c.bin out/p.txt 2>/dev/null; then fail "przyjęto zmieniony szyfrogram"; fi
done
echo "OK: odrzucony"
echo "WSZYSTKO OK"
