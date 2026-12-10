plugins {
    alias(libs.plugins.android.application)
}

android {
    namespace = "kr.foms.tablet"
    compileSdk = 36

    defaultConfig {
        applicationId = "kr.foms.tablet"
        minSdk = 26
        targetSdk = 36
        versionCode = 2
        versionName = "0.2.0-shell"

        // 잉크 라이브러리의 네이티브 조각은 ABI 마다 붙는다 — 태블릿에 맞는 것만 넣어 APK 를 줄인다.
        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a")
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.ink.authoring)
    implementation(libs.androidx.ink.brush)
    implementation(libs.androidx.ink.rendering)
    implementation(libs.androidx.ink.strokes)
    implementation(libs.androidx.input.motionprediction)
    implementation(libs.androidx.webkit)
    testImplementation(libs.junit)
}
