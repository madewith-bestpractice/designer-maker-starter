#!/bin/zsh
# Upload a built .ipa (or Mac .pkg) to App Store Connect with altool. Dry run by default.
#   upload_ios.sh <file.ipa|file.pkg> [ios|macos]              preview: prints what it would send
#   upload_ios.sh <file.ipa|file.pkg> [ios|macos] --validate   also asks Apple to validate it (no upload)
#   upload_ios.sh <file.ipa|file.pkg> [ios|macos] --send       uploads
# Needs ASC_KEY_ID and ASC_ISSUER_ID; altool finds the .p8 in ~/.appstoreconnect/private_keys.
# Build first, for example:
#   flutter build ipa --release --export-options-plist=store/api/export_ios.plist
# (put your own Team ID in export_ios.plist first).
# An upload alone changes nothing customers see; a build only goes out when you attach it
# to a version and submit it (ios_release.py).
set -eu
F=${1:?usage: upload_ios.sh <file.ipa|file.pkg> [ios|macos] [--validate|--send]}; shift
T=ios; MODE=preview
for arg in "$@"; do
  case $arg in
    ios|macos) T=$arg;;
    --send) MODE=send;;
    --validate) MODE=validate;;
    *) echo "unknown argument: $arg"; exit 1;;
  esac
done
[[ -f $F ]] || { echo "no such file: $F"; exit 1; }
if [[ $T == ios ]]; then
  TMP=$(mktemp -d); unzip -q -o "$F" 'Payload/*.app/Info.plist' -d $TMP
  P=$(echo $TMP/Payload/*.app/Info.plist)
  echo "$F: $(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' $P) $(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' $P) ($(/usr/libexec/PlistBuddy -c 'Print CFBundleVersion' $P))"
  rm -rf $TMP
else
  echo "$F: macOS package"
fi
if [[ $MODE == preview ]]; then
  echo "dry run: nothing uploaded (add --validate to have Apple check it, --send to upload)"
  exit 0
fi
[[ -n ${ASC_KEY_ID:-} && -n ${ASC_ISSUER_ID:-} ]] || { echo "set ASC_KEY_ID and ASC_ISSUER_ID"; exit 1; }
if [[ $MODE == validate ]]; then
  xcrun altool --validate-app -f "$F" -t $T --apiKey "$ASC_KEY_ID" --apiIssuer "$ASC_ISSUER_ID"
else
  echo "uploading…"
  xcrun altool --upload-app -f "$F" -t $T --apiKey "$ASC_KEY_ID" --apiIssuer "$ASC_ISSUER_ID"
fi
