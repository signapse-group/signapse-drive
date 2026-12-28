plugins {
    id("com.android.application") version "8.9.2"
    id("org.jetbrains.kotlin.android") version "2.2.21"
}

android {
    namespace = "com.signapse.drive.lab"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.signapse.drive.lab"
        minSdk = 33
        targetSdk = 33
        versionCode = 1
        versionName = "0.1-lab"
    }
    buildTypes {
        create("emulator") {
            initWith(getByName("debug"))
            ndk { abiFilters += "x86_64" }
        }
        getByName("debug") { ndk { abiFilters += "arm64-v8a" } }
        getByName("release") { ndk { abiFilters += "arm64-v8a" } }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    testOptions.unitTests.all { it.useJUnitPlatform() }
}
kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }

dependencies {
    implementation(files("libs/sherpa.aar"))
    testImplementation("io.kotest:kotest-runner-junit5:5.9.1")
}
