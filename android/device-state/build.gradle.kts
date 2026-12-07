// Pure Kotlin/JVM module: the observable device-state models and a holder that
// exposes them as StateFlow. No Android dependencies, so it stays testable and
// framework-free. It depends on bluetooth-protocol for the decoded frame types.
plugins {
    alias(libs.plugins.kotlin.jvm)
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    api(project(":bluetooth-protocol"))
    api(libs.kotlinx.coroutines.core)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.core)
}
