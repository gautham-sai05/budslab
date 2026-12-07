// Top-level build file. Plugins are declared here with `apply false` so that
// the actual version is resolved once from the version catalog and applied in
// each module's own build script.
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.android.library) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.jvm) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
