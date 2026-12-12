#!/usr/bin/env bash
# Instaluje (bez sudo, do ~/.local/wdc-lab5): Go 1.26.12 i OpenSSL FIPS Provider 3.1.2 (CMVP #4985).
set -euo pipefail
P="$HOME/.local/wdc-lab5"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$P"; cd "$T"

if [ ! -x "$P/go/bin/go" ]; then
  wget -q https://go.dev/dl/go1.26.12.linux-amd64.tar.gz
  echo "625e6b3f7170876645a980a9c5813c1bba8b3182ba2d06f002b8dcbb599b9f1f  go1.26.12.linux-amd64.tar.gz" | sha256sum -c
  tar -C "$P" -xzf go1.26.12.linux-amd64.tar.gz
fi

if [ ! -f "$P/fips/fips.so" ]; then
  wget -q https://github.com/openssl/openssl/releases/download/openssl-3.1.2/openssl-3.1.2.tar.gz
  echo "a0ce69b8b97ea6a35b96875235aa453b966ba3cba8af2de23657d8b6767d6539  openssl-3.1.2.tar.gz" | sha256sum -c
  tar -xzf openssl-3.1.2.tar.gz
  cd openssl-3.1.2
  # zgodnie z Security Policy: tylko "enable-fips", bez dodatkowych flag
  ./Configure enable-fips >/dev/null
  make -j"$(nproc)" >/dev/null
  mkdir -p "$P/fips"
  cp providers/fips.so "$P/fips/"
fi

# self-testy modułu + suma integralności
openssl fipsinstall -module "$P/fips/fips.so" -out "$P/fips/fipsmodule.cnf"

cat > "$P/fips/openssl.cnf" <<CNF
openssl_conf = openssl_init
.include $P/fips/fipsmodule.cnf

[openssl_init]
providers = provider_sect
alg_section = algorithm_sect

[provider_sect]
fips = fips_sect
base = base_sect

[base_sect]
activate = 1

[algorithm_sect]
default_properties = fips=yes
CNF
echo "Gotowe: $P"
