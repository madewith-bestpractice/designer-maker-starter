#!/bin/zsh
# Upload a built .ipa (or Mac .pkg) to App Store Connect with altool.
#   upload_ios.sh <file.ipa|file.pkg> [ios|macos]
# Needs ASC_KEY_ID and ASC_ISSUER_ID; altool finds the .p8 in ~/.appstoreconnect/private_keys.
# Build first, for example:
#   flutter build ipa --release --export-options-plist=store/api/export_ios.plist
# (put your own Team ID in export_ios.plist first). Prints the version and build it is sending.
# This always uploads: there is no dry run. The upload alone changes nothing customers see;
# a build only goes out when you attach it to a version and submit it (ios_release.py).
set -eu
F=$1; T=${2:-ios}
[[ -n ${ASC_KEY_ID:-} && -n ${ASC_ISSUER_ID:-} ]] || { echo "set ASC_KEY_ID and ASC_ISSUER_ID"; exit 1; }
[[ -f $F ]] || { echo "no such file: $F"; exit 1; }
if [[ $T == ios ]]; then
  TMP=$(mktemp -d); unzip -q -o "$F" 'Payload/*.app/Info.plist' -d $TMP
  P=$(echo $TMP/Payload/*.app/Info.plist)
  echo "sending $(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' $P) $(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' $P) ($(/usr/libexec/PlistBuddy -c 'Print CFBundleVersion' $P))"
  rm -rf $TMP
fi
xcrun altool --upload-app -f "$F" -t $T --apiKey "$ASC_KEY_ID" --apiIssuer "$ASC_ISSUER_ID"
