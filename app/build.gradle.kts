import java.security.MessageDigest

plugins {
    id("com.android.application") version "8.9.2"
    id("org.jetbrains.kotlin.android") version "2.2.21"
}

// Internal BS12 trials only. Never pick up other Lab weights, recordings or reports.
val trialLab = providers.gradleProperty("trialLab").orNull
val r4Control = providers.gradleProperty("r4Control").orNull?.toBooleanStrict() ?: false
if (r4Control) layout.buildDirectory.set(rootProject.layout.buildDirectory.dir("r4-control"))
val tinyHash = "dc9aaa3508de6a32bb1b379a6dc09ea99c4494ad6c3d4c13c1e18aab7876bd63"
val trialAbis = mapOf("trial" to "arm64-v8a", "trialEmulator" to "x86_64")
val trialPins = mapOf(
    "r4-extended.onnx" to ("cabin_pin" to "349c53e3d803efc8e264fe1fc7f72a8592b5d45b4011d294f783a2e4984d2734"),
    "music-veto.f32" to ("music_verifier_pin" to "cd500f30d9afdbff35123aa4adc9520d73760107fdb16c32176088e9709e89b2"),
    "music-veto-bed.f32" to ("music_bed_pin" to "78f72b6946b48f2466e749a66a495144b851aa9b34e4938037612c7e27c091c2"),
    "wake-prefix.f32" to ("wake_prefix_pin" to "f9bb01bc7a85f1a7bb888a854711abfd54ac3ace543115e77f320c59e151e878")
)

abstract class StageTrialModels : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NAME_ONLY)
    abstract val models: ConfigurableFileCollection
    @get:Input abstract val hashes: MapProperty<String, String>
    @get:OutputDirectory abstract val output: DirectoryProperty

    @TaskAction fun stage() {
        val files = models.files
        val pins = hashes.get()
        check(files.size == pins.size && pins.isNotEmpty() && files.map { it.name }.toSet() == pins.keys)
        output.get().asFile.walkTopDown().filter { it.isFile && it.name !in pins }.forEach { check(it.delete()) }
        val dir = output.get().dir("r").asFile
        dir.mkdirs()
        val buffer = ByteArray(65536)
        for (source in files) {
            check(source.isFile) { "Missing trial model: $source" }
            val digest = MessageDigest.getInstance("SHA-256")
            source.inputStream().use { input ->
                dir.resolve(source.name).outputStream().use { out ->
                    while (true) {
                        val n = input.read(buffer)
                        if (n < 0) break
                        digest.update(buffer, 0, n)
                        out.write(buffer, 0, n)
                    }
                }
            }
            check(digest.digest().joinToString("") { "%02x".format(it) } == pins[source.name]) {
                "Trial R SHA-256 mismatch: ${source.name}"
            }
        }
        check(output.get().asFile.walkTopDown().filter { it.isFile }.map {
            it.relativeTo(output.get().asFile).invariantSeparatorsPath
        }.toSet() == pins.keys.map { "r/$it" }.toSet()) { "Unexpected trial assets. Clean the generated trial directory." }
    }
}

android {
    namespace = "com.signapse.drive.lab"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.signapse.drive.lab"
        minSdk = 33
        targetSdk = 33
        versionCode = 4
        versionName = "0.4-m4"
        resValue("bool", "use_tiny_asr", "false") // historical Lab variants
        resValue("string", "tiny_pin", tinyHash)
        resValue("string", "encoder_pin", "disabled")
        resValue("string", "cabin_pin", "disabled")
        resValue("string", "ort_pin", "disabled")
        resValue("string", "wake_prefix_pin", "disabled")
        resValue("bool", "disable_asr_arena", "false")
        val verifier = providers.gradleProperty("musicVerifierSha256").orNull
        require(verifier == null || verifier.matches(Regex("[0-9a-f]{64}")))
        resValue("string", "music_verifier_pin", verifier ?: "disabled")
        val bed = providers.gradleProperty("musicBedSha256").orNull
        require(bed == null || (verifier != null && bed != verifier && bed.matches(Regex("[0-9a-f]{64}"))))
        resValue("string", "music_bed_pin", bed ?: "disabled")
    }
    buildTypes {
        for ((type, abi) in trialAbis) {
            create(type) {
                initWith(getByName("debug"))
                signingConfig = signingConfigs.getByName("debug")
                ndk { abiFilters.clear(); abiFilters += abi }
                resValue("bool", "disable_asr_arena", "true")
                manifestPlaceholders["trialLabel"] = if (r4Control) "Signapse Drive R4" else "Signapse Drive BS12"
                resValue("bool", "use_tiny_asr", (!r4Control).toString())
                trialPins.values.forEach { (key, pin) -> resValue("string", key, pin) }
            }
        }
        create("emulator") {
            initWith(getByName("debug"))
            if (providers.gradleProperty("disableAsrArena").orNull?.toBooleanStrict() == true) {
                resValue("bool", "disable_asr_arena", "true")
            }
            providers.gradleProperty("viEncoderSha256").orNull?.let { pin ->
                require(pin.matches(Regex("[0-9a-f]{64}")))
                resValue("string", "encoder_pin", pin)
            }
            providers.gradleProperty("cabinEncoderSha256").orNull?.let { pin ->
                require(pin.matches(Regex("[0-9a-f]{64}")))
                resValue("string", "cabin_pin", pin)
            }
            providers.gradleProperty("cabinOrtSha256").orNull?.let { pin ->
                require(pin.matches(Regex("[0-9a-f]{64}")))
                resValue("string", "ort_pin", pin)
            }
            providers.gradleProperty("wakePrefixSha256").orNull?.let { pin ->
                require(pin.matches(Regex("[0-9a-f]{64}")))
                resValue("string", "wake_prefix_pin", pin)
            }
            ndk { abiFilters += "x86_64" }
        }
        getByName("debug") { ndk { abiFilters += "arm64-v8a" } }
        getByName("release") { ndk { abiFilters += "arm64-v8a" } }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    testOptions.unitTests.all {
        it.useJUnitPlatform()
        val corpus = rootProject.file("intent/v3")
        it.inputs.files(corpus.resolve("models"), corpus.resolve("cases.csv"))
        it.systemProperty("drive.corpus", corpus.absolutePath)
    }
    if (!r4Control && trialLab != null) {
        trialAbis.keys.forEach { sourceSets.getByName(it).jniLibs.srcDir(file(trialLab).resolve("tiny-v8/android/jni")) }
    }
    sourceSets.getByName("trialEmulator").java.srcDirs("src/trial/java", "src/emulator/java")
    sourceSets.getByName("main").resources.srcDir(rootProject.file("intent/bridge/resources"))
    sourceSets.getByName("test").resources.apply {
        srcDir(rootProject.file("intent/bridge"))
        include("evidence-boundaries.csv")
    }
}

androidComponents {
    beforeVariants { variant ->
        if (variant.buildType.orEmpty() in trialAbis.keys && trialLab.isNullOrBlank()) variant.enable = false
    }
    onVariants { variant ->
        if (variant.buildType.orEmpty() in trialAbis.keys) {
            variant.applicationId.set(when {
                r4Control -> "com.signapse.drive.r4control"
                variant.buildType == "trialEmulator" -> "com.signapse.drive.tinytest"
                else -> "com.signapse.drive.bs12test"
            })
            val lab = file(requireNotNull(trialLab))
            val engineFiles = if (r4Control) listOf(
                "r4-extended.onnx", "cabin-r4/r4-decoder.onnx", "cabin-r4/r4-joiner.onnx",
                "cabin-r4/tokens.txt"
            ) else listOf("tiny-v8/android/vi-tdt.tzf")
            val trialFiles = (engineFiles + listOf("music-veto.f32", "music-veto-bed.f32",
                "silero.onnx", "prefix/wake-prefix.f32"
            )).map { lab.resolve(it) } + listOf("ft.f32", "ft.json", "svm.f32", "svm.json").map {
                rootProject.file("intent/v3/models/$it")
            }
            val known = listOf("models.sha256", "r4.sha256").flatMap {
                file("src/main/assets/$it").readLines()
            }.associate { it.substringAfter("  ") to it.substringBefore("  ") } +
                trialPins.mapValues { it.value.second } + ("vi-tdt.tzf" to tinyHash)
            val stage = tasks.register<StageTrialModels>("stage${variant.name.replaceFirstChar { it.uppercase() }}Models") {
                models.from(trialFiles)
                hashes.set(trialFiles.associate { it.name to known.getValue(it.name) })
            }
            variant.sources.assets!!.addGeneratedSourceDirectory(stage, StageTrialModels::output)
        }
    }
}
// Import just the agreed M1.2 inference sources, excluding its benchmarks and weights.
val intentSources = tasks.register<Sync>("prepareIntentSources") {
    from(rootProject.file("intent/v2/IntentVi.kt"))
    from(rootProject.file("intent/v3/Fusion.kt"))
    from(rootProject.file("intent/bridge/IntentBridge.kt"))
    from(rootProject.file("intent/bridge/Evidence.kt"))
    into(layout.buildDirectory.dir("generated/intent"))
}
kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
    sourceSets.getByName("main").kotlin.srcDir(intentSources)
}

dependencies {
    implementation(files("libs/sherpa.aar"))
    testImplementation("org.json:json:20240303")
    testImplementation("io.kotest:kotest-runner-junit5:5.9.1")
}
