#!/bin/zsh
# Store-clean status bar on an iOS simulator: 9:41, full Wi-Fi and cellular, 100% battery
# (discharging, so no charging bolt), no carrier name.   status_bar.sh <udid> [clear]
D=${1:?udid}
if [[ ${2:-} == clear ]]; then xcrun simctl status_bar $D clear; exit; fi
xcrun simctl status_bar $D override --time "9:41" --dataNetwork wifi --wifiMode active --wifiBars 3 \
  --cellularMode active --cellularBars 4 --batteryState discharging --batteryLevel 100 --operatorName ""
