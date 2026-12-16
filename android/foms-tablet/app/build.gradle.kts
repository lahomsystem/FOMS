import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
}

// 출시 서명 열쇠는 저장소 밖에 둔다(저장소가 공개다). 기본 위치 ~/.foms-tablet/keystore.properties,
// 다른 곳이면 환경 변수 FOMS_TABLET_KEYSTORE_PROPS. 파일이 없으면 출시판은 서명 없이 만들어진다.
// 태블릿에 실제로 보내는 APK 는 tools/sign-release.sh 가 apksigner 로 열쇠 바꿈 이력(lineage)을 넣어 다시 서명한 것이다.
// 그 스크립트는 -PfomsUnsignedRelease 로 Gradle 서명을 건너뛰게 한다.
val releaseKeystoreProps: Properties? = run {
    val path = System.getenv("FOMS_TABLET_KEYSTORE_PROPS")
        ?: "${System.getProperty("user.home")}/.foms-tablet/keystore.properties"
    val f = file(path)
    if (!f.isFile || project.hasProperty("fomsUnsignedRelease")) null
    else Properties().apply { f.inputStream().use { load(it) } }
}

android {
    namespace = "kr.foms.tablet"
    compileSdk = 36

    defaultConfig {
        applicationId = "kr.foms.tablet"
        minSdk = 26
        targetSdk = 36
        versionCode = 10
        versionName = "0.3.7"

        // 잉크 라이브러리의 네이티브 조각은 ABI 마다 붙는다 — 태블릿에 맞는 것만 넣어 APK 를 줄인다.
        ndk {
            abiFilters += listOf("arm64-v8a", "armeabi-v7a")
        }
    }

    signingConfigs {
        if (releaseKeystoreProps != null) {
            create("release") {
                storeFile = file(releaseKeystoreProps.getProperty("storeFile"))
                storePassword = releaseKeystoreProps.getProperty("storePassword")
                keyAlias = releaseKeystoreProps.getProperty("keyAlias")
                keyPassword = releaseKeystoreProps.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            isDebuggable = false
            isMinifyEnabled = false
            if (releaseKeystoreProps != null) signingConfig = signingConfigs.getByName("release")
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
