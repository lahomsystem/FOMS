#!/usr/bin/env bash
# 공장 태블릿 앱 출시판 만들기 + 서명 (Git Bash 에서: bash tools/sign-release.sh)
#
# 왜 apksigner 로 따로 서명하나:
#   처음 태블릿에 깐 앱은 이 PC 의 디버그 열쇠로 서명됐다. 안드로이드는 다른 열쇠로 서명된 새 버전을 거절하므로,
#   APK 서명 v3 의 "열쇠 바꿈 이력(lineage: 디버그 열쇠 → 출시 열쇠)"을 넣어야 지우지 않고 바로 올라간다.
#   Gradle 서명 설정은 lineage 를 넣지 못해서, Gradle 은 서명 없이 만들고 여기서 apksigner 로 서명한다.
#
# 비밀 값은 이 파일에 없다. 열쇠와 비밀번호는 저장소 밖 keystore.properties 에서 읽는다
# (기본 ~/.foms-tablet/keystore.properties, 다른 곳이면 FOMS_TABLET_KEYSTORE_PROPS).
# 필요한 칸: storeFile storePassword keyAlias keyPassword lineageFile oldStoreFile oldKeyAlias
# 옛(디버그) 열쇠 비밀번호는 안드로이드 기본값 android 다. 안드로이드 8.x(API 26·27) 기기는 옛 열쇠 서명(v2)만 보므로
# 출시 때마다 옛 열쇠도 꼭 있어야 한다 — ~/.foms-tablet 폴더째 따로 보관해 둔다.
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
PROPS="${FOMS_TABLET_KEYSTORE_PROPS:-$HOME/.foms-tablet/keystore.properties}"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-${LOCALAPPDATA:-}/Android/Sdk}}"
BT="$SDK/build-tools/${BUILD_TOOLS_VERSION:-36.1.0}"

if [ -f "$BT/apksigner.bat" ]; then APKSIGNER="$BT/apksigner.bat"; else APKSIGNER="$BT/apksigner"; fi
ZIPALIGN="$BT/zipalign"; [ -f "$BT/zipalign.exe" ] && ZIPALIGN="$BT/zipalign.exe"
AAPT2="$BT/aapt2"; [ -f "$BT/aapt2.exe" ] && AAPT2="$BT/aapt2.exe"

[ -f "$PROPS" ] || { echo "서명 설정 파일이 없습니다: $PROPS" >&2; exit 1; }
prop() { sed -n "s/^$1=//p" "$PROPS" | tr -d '\r' | head -n 1; }

STORE_FILE="$(prop storeFile)"
KEY_ALIAS="$(prop keyAlias)"
LINEAGE="$(prop lineageFile)"
OLD_STORE="$(prop oldStoreFile)"
OLD_ALIAS="$(prop oldKeyAlias)"
for v in STORE_FILE KEY_ALIAS LINEAGE OLD_STORE OLD_ALIAS; do
  [ -n "${!v}" ] || { echo "keystore.properties 에 값이 비었습니다: $v" >&2; exit 1; }
done
for f in "$STORE_FILE" "$LINEAGE" "$OLD_STORE"; do
  [ -f "$f" ] || { echo "파일이 없습니다: $f" >&2; exit 1; }
done
# 비밀번호는 화면에 찍지 않고 환경 변수로만 apksigner 에 넘긴다.
FOMS_NEW_STORE_PASS="$(prop storePassword)"
FOMS_NEW_KEY_PASS="$(prop keyPassword)"
export FOMS_NEW_STORE_PASS FOMS_NEW_KEY_PASS

cd "$HERE"
./gradlew.bat assembleRelease -PfomsUnsignedRelease --console=plain

UNSIGNED="app/build/outputs/apk/release/app-release-unsigned.apk"
[ -f "$UNSIGNED" ] || { echo "서명 전 APK 가 없습니다: $UNSIGNED" >&2; exit 1; }

BADGING="$("$AAPT2" dump badging "$UNSIGNED" | head -n 1 | tr -d '\r')"
VERSION_NAME="$(printf '%s' "$BADGING" | sed -n "s/.*versionName='\([^']*\)'.*/\1/p")"
VERSION_CODE="$(printf '%s' "$BADGING" | sed -n "s/.*versionCode='\([^']*\)'.*/\1/p")"
DEBUGGABLE="$("$AAPT2" dump badging "$UNSIGNED" | grep -c "application-debuggable" || true)"
[ "$DEBUGGABLE" = "0" ] || { echo "출시판이 debuggable 입니다 — 멈춥니다" >&2; exit 1; }

OUT_DIR="build/release"
mkdir -p "$OUT_DIR"
ALIGNED="$OUT_DIR/aligned.apk"
OUT="$OUT_DIR/foms-tablet-$VERSION_NAME.apk"

# 네이티브 조각(.so)은 16KB 쪽 경계에 맞춘다(안드로이드 15 이후 16KB 쪽 기기 대비).
"$ZIPALIGN" -P 16 -f 4 "$UNSIGNED" "$ALIGNED"

# 첫 서명자 = 옛(디버그) 열쇠, 다음 서명자 = 출시 열쇠. API 28 이상은 v3 로 출시 열쇠 + 바꿈 이력을 본다.
"$APKSIGNER" sign \
  --ks "$OLD_STORE" --ks-key-alias "$OLD_ALIAS" --ks-pass pass:android --key-pass pass:android \
  --next-signer \
  --ks "$STORE_FILE" --ks-key-alias "$KEY_ALIAS" --ks-pass env:FOMS_NEW_STORE_PASS --key-pass env:FOMS_NEW_KEY_PASS \
  --lineage "$LINEAGE" \
  --rotation-min-sdk-version 28 \
  --out "$OUT" "$ALIGNED"
rm -f "$ALIGNED" "$OUT.idsig"

"$ZIPALIGN" -c -P 16 4 "$OUT" >/dev/null || { echo "정렬 확인 실패" >&2; exit 1; }
"$APKSIGNER" verify -v --print-certs "$OUT"
echo
"$APKSIGNER" lineage --in "$OUT" --print-certs | grep -E "DN|certificate SHA-256"

SHA="$(sha256sum "$OUT" | cut -d' ' -f1)"
TAG="${FOMS_TABLET_TAG:-tablet-v$VERSION_NAME}"
echo
echo "APK      : $HERE/$OUT"
echo "versionCode $VERSION_CODE · versionName $VERSION_NAME"
echo "sha256   : $SHA"
echo "tablet-version.json (GitHub 릴리스 태그를 $TAG 로 만들 때):"
echo "{\"code\":$VERSION_CODE,\"name\":\"$VERSION_NAME\",\"url\":\"https://github.com/lahomsystem/FOMS/releases/download/$TAG/$(basename "$OUT")\",\"sha256\":\"$SHA\"}"
