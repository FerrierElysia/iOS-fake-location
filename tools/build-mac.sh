#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build release
archive=build/idevice.zip
if [ ! -f "$archive" ]; then
  curl -fL --retry 3 https://github.com/jkcoxson/idevice/releases/download/v0.1.68/idevice-xcframework-v0.1.68.zip -o "$archive"
fi
echo "c9eccdd1942de756d746a2569d93302774ab0eff1cff314ec8118f768b3d8dc7  $archive" | shasum -a 256 -c -
dir=build/swift/IDevice.xcframework/ios-arm64
unzip -oq "$archive" 'swift/IDevice.xcframework/ios-arm64/*' -d build
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
(
 cd Link
 go mod download
 go mod verify
 GOOS=ios GOARCH=arm64 CGO_ENABLED=1 CC="$(xcrun --sdk iphoneos -f clang)" \
 CGO_CFLAGS="-isysroot $sdk -arch arm64 -miphoneos-version-min=17.4" \
 CGO_LDFLAGS="-isysroot $sdk -arch arm64 -miphoneos-version-min=17.4" \
 go build -trimpath -buildvcs=false -buildmode=c-archive -o ../build/local.a .
)
xcrun --sdk iphoneos clang -arch arm64 -miphoneos-version-min=17.4 -Os -fobjc-arc -fblocks \
 -I"$dir/Headers" Native/Engine.c Native/LocalService.c Native/Store.m Native/App.m "$dir/libidevice_ffi.a" build/local.a \
 -framework UIKit -framework Foundation -framework CoreFoundation -framework WebKit \
 -framework CoreLocation -framework Security -Wl,-dead_strip -o build/FakeLoc
python3 tools/ipa.py

