#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
out="$PWD/build/FotoTakip-Saha.apk"
d=$(mktemp -d)
cp -r android fototakip web LICENSE "$d/"
cd "$d"
sed -i 's/tr[.]fototakip[.]mobile/tr.fototakip.saha/g;s/android:label="FotoTakip"/android:label="FotoTakip Saha"/' android/*.java android/AndroidManifest.xml
sed -i 's/Java_tr_fototakip_mobile/Java_tr_fototakip_saha/g' android/entry.c
sed -i 's@tr/fototakip/mobile@tr/fototakip/saha@g' android/build.sh
FT_OUTPUT="$out" bash android/build.sh
