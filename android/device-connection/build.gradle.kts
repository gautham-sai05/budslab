// Android library: the RFCOMM/SPP transport. It needs android.bluetooth, so it
// is an Android library rather than a plain JVM module. It owns the socket, the
// read loop and the Repository that exposes decoded state as Flows.
plugins {
    alias(libs.plugins.android.library)
    alias(libs.plugins.kotlin.android)
}

android {
    namespace = "com.budslab.connection"
    compileSdk = 35

    defaultConfig {
        minSdk = 26
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    api(project(":bluetooth-protocol"))
    api(project(":device-state"))
    implementation(libs.kotlinx.coroutines.android)
}
