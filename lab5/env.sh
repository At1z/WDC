# source env.sh   - włącza tryb FIPS dla bieżącej powłoki
P="$HOME/.local/wdc-lab5"
export PATH="$P/go/bin:$PATH"
export GOTOOLCHAIN=local
export GOFIPS140=v1.0.0                       # Go Cryptographic Module, CMVP #5247
export OPENSSL_CONF="$P/fips/openssl.cnf"     # OpenSSL FIPS Provider 3.1.2, CMVP #4985
export OPENSSL_MODULES="$P/fips"
export CRYPTOGRAPHY_OPENSSL_NO_LEGACY=1
