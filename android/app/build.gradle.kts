plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "vn.timmolietsi.app"
    compileSdk {
        version = release(37) {
        }
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }

    defaultConfig {
        applicationId = "vn.timmolietsi.app"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
        // Bản debug gọi backend trên máy tính qua `adb reverse tcp:8000 tcp:8000`
        // (dùng được cho máy ảo Android Studio, LDPlayer và điện thoại cắm cáp).
        // Có thể đổi địa chỉ ngay trong app ở màn hình đăng nhập.
        buildConfigField("String", "API_BASE_URL", "\"http://127.0.0.1:8000/api/\"")
    }

    buildTypes {
        release {
            // Đổi thành tên miền thật trước khi phát hành
            buildConfigField("String", "API_BASE_URL", "\"https://timmolietsi.vn/api/\"")
            optimization {
                enable = false
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    debugImplementation(libs.androidx.compose.ui.tooling)
}
