plugins {
    id("com.android.application") version "8.9.2"
}

android {
    namespace = "com.signapse.mock.maps"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.signapse.mock.maps"
        minSdk = 33
        targetSdk = 33
    }
}

// Test target only. No distributable release variant.
androidComponents.beforeVariants(androidComponents.selector().withBuildType("release")) {
    it.enable = false
}
