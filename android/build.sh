#!/usr/bin/env bash
set -euo pipefail
umask 077
root=$(cd "$(dirname "$0")/.." && pwd)
cache=${FT_CACHE:-"$HOME/.cache/fototakip"}
out=${FT_OUTPUT:-"$root/build/FotoTakip.apk"}
mkdir -p "$cache" "$(dirname "$out")"
out=$(realpath -m "$out")
cache=$(realpath "$cache")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$cache"
fetch(){
  if [[ ! -s $1 ]]; then
    curl -fsSL --retry 2 "$2" -o "$1.part" && mv "$1.part" "$1"
  fi
}
fetch b.zip https://dl.google.com/android/repository/build-tools_r35_linux.zip
fetch p.zip https://dl.google.com/android/repository/platform-35_r02.zip
fetch ecj.jar https://repo.maven.apache.org/maven2/org/eclipse/jdt/ecj/3.39.0/ecj-3.39.0.jar
fetch py.tgz https://www.python.org/ftp/python/3.14.2/python-3.14.2-aarch64-linux-android.tar.gz
if ! compgen -G 'ziglang-0.13.0*.whl' >/dev/null; then
  python3 -m pip download --only-binary=:all: --no-deps ziglang==0.13.0
fi
if fetch cf.deb https://packages.termux.dev/apt/termux-main/pool/main/c/cloudflared/cloudflared_2026.12.0_aarch64.deb; then
  sha256sum -c "$root/android/dependencies.sha256"
  dpkg-deb -x cf.deb "$work/cf"
  cp "$work/cf/data/data/com.termux/files/usr/bin/cloudflared" "$work/tunnel"
else
  grep -v ' cf.deb$' "$root/android/dependencies.sha256" | sha256sum -c -
  fetch old.apk https://raw.githubusercontent.com/yuzay26-del/fototakip/854059c01c966a7fac27f11ae82443c7992de5aa/downloads/FotoTakip-0.8.0.apk
  unzip -p old.apk lib/arm64-v8a/libcloudflared.so > "$work/tunnel"
fi
cd "$work"
echo '965e2f9b92482249e15021346ece9dddf768691bce696b38b64744fac267c671  tunnel' | sha256sum -c -
unzip -q "$cache/b.zip"
unzip -q "$cache/p.zip"
unzip -q "$cache"/ziglang-0.13.0*.whl -d cc
chmod +x cc/ziglang/zig
tar xzf "$cache/py.tgz"
mkdir -p lib/arm64-v8a classes assets generated
mv tunnel lib/arm64-v8a/libcloudflared.so
cp prefix/lib/{libpython3.14,libcrypto_python,libssl_python,libsqlite3_python}.so lib/arm64-v8a/
export ZIG_GLOBAL_CACHE_DIR="$work/zigcache" PATH="$work/android-15:$PATH"
cc/ziglang/zig cc -target aarch64-linux-android -ffreestanding -fPIC -nostdlib -shared -Wl,-z,max-page-size=16384 "$root/android/entry.c" -Lprefix/lib -lpython3.14 -o lib/arm64-v8a/libentry.so
aapt package -f -m -J generated -M "$root/android/AndroidManifest.xml" -S "$root/android/res" -I android-35/android.jar
java -jar "$cache/ecj.jar" -8 -encoding UTF-8 -nowarn -classpath android-35/android.jar -d classes "$root"/android/*.java generated/tr/fototakip/mobile/R.java
d8 --lib android-35/android.jar --min-api 26 classes/tr/fototakip/mobile/*.class
cp "$root/android/cloudflared-LICENSE.txt" assets/
python3 - "$root" <<'PY'
from pathlib import Path
import sys, zipfile
root = Path(sys.argv[1])
with zipfile.ZipFile("assets/runtime.zip","w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    for name in ("boot.py", "storage.py", "lan.py"):
        z.write(root/"android"/name, name)
    z.write(root/"LICENSE","LICENSE")
    for base,d in [(Path("prefix"),"lib/python3.14"),(root,"fototakip"),(root,"web")]:
        for f in sorted((base/d).rglob("*")):
            if f.is_file() and not set(f.parts)&{"__pycache__","test","tests","idlelib","tkinter","ensurepip"} and not f.name.startswith("_test"):
                if base == root and (f.is_symlink() or not f.name.endswith("LICENSE") and f.suffix not in {".py",".js",".css",".html",".svg",".png",".webmanifest",".txt",".woff2",".ico",".json"}):
                    raise ValueError(f.name)
                z.write(f,f.relative_to(base))
PY
aapt package -f -M "$root/android/AndroidManifest.xml" -S "$root/android/res" -A assets -I android-35/android.jar -F unsigned.apk
zip -q unsigned.apk classes.dex lib/arm64-v8a/*.so
zipalign -f 4 unsigned.apk aligned.apk
if [[ -z ${FT_KEYSTORE:-} && -z ${FT_PASS_FILE:-} ]]; then
  echo "Geçici test imzası kullanılıyor."
  FT_KEYSTORE="$work/test.p12"
  FT_PASS_FILE="$work/pass"
  openssl rand -hex 32 > "$FT_PASS_FILE"
  keytool -genkeypair -keystore "$FT_KEYSTORE" -storepass:file "$FT_PASS_FILE" -alias test -keyalg RSA -validity 3650 -dname "CN=FotoTakip Test"
fi
apksigner sign --ks "${FT_KEYSTORE:?}" --ks-pass "file:${FT_PASS_FILE:?}" --v4-signing-enabled false --out signed.apk aligned.apk
apksigner verify --verbose signed.apk
cp signed.apk "$out"
sha256sum "$out"
