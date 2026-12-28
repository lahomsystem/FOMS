// 루트 빌드 파일 — 플러그인 버전은 gradle/libs.versions.toml 한 곳에서만 정한다.
plugins {
    alias(libs.plugins.android.application) apply false
}
