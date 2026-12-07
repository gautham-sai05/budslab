// Pure Kotlin/JVM module: no Android dependencies, so the frame parser can be
// unit-tested on the JVM and reused outside Android. It is the Kotlin mirror of
// tools/enco_decode.py and the single source of inbound-frame decoding.
plugins {
    alias(libs.plugins.kotlin.jvm)
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    testImplementation(libs.junit)
}
