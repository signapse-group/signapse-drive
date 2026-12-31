#include <jni.h>
#include <string.h>
#include "tinyasr.h"

#define JNI(name) Java_com_signapse_drive_lab_TinyNative_##name

JNIEXPORT jlong JNICALL JNI(open)(JNIEnv *env, jobject self, jstring path, jstring vad) {
    const char *asr_path = (*env)->GetStringUTFChars(env, path, NULL);
    if (!asr_path) return 0;
    const char *vad_path = (*env)->GetStringUTFChars(env, vad, NULL);
    tinyasr_models *model = NULL;
    if (vad_path) {
        char err[512];
        model = tinyasr_load_file(asr_path, vad_path, err, sizeof err);
        if (model) tinyasr_set_threads(model, 1);
        (*env)->ReleaseStringUTFChars(env, vad, vad_path);
    }
    (*env)->ReleaseStringUTFChars(env, path, asr_path);
    return (jlong)(intptr_t)model;
}

JNIEXPORT jlong JNICALL JNI(start)(JNIEnv *env, jobject self, jlong handle, jfloatArray audio) {
    char err[512];
    jsize n = (*env)->GetArrayLength(env, audio);
    tinyasr_file *file = tinyasr_file_new((tinyasr_models *)(intptr_t)handle, "vi", 4, err, sizeof err);
    if (!file) return 0;
    jfloat *data = (*env)->GetFloatArrayElements(env, audio, NULL);
    if (!data) {
        tinyasr_file_free(file);
        return 0;
    }
    tinyasr_file_push(file, data, n);
    (*env)->ReleaseFloatArrayElements(env, audio, data, JNI_ABORT);
    tinyasr_file_finish(file);
    return (jlong)(intptr_t)file;
}

// JSON is standard UTF-8, not the modified UTF-8 used by NewStringUTF.
JNIEXPORT jbyteArray JNICALL JNI(next)(JNIEnv *env, jobject self, jlong file) {
    const char *json = tinyasr_file_next((tinyasr_file *)(intptr_t)file);
    if (!json) return NULL;
    jsize n = (jsize)strlen(json);
    jbyteArray bytes = (*env)->NewByteArray(env, n);
    if (bytes) (*env)->SetByteArrayRegion(env, bytes, 0, n, (const jbyte *)json);
    return bytes;
}

JNIEXPORT void JNICALL JNI(finish)(JNIEnv *env, jobject self, jlong file) {
    tinyasr_file_free((tinyasr_file *)(intptr_t)file);
}

JNIEXPORT void JNICALL JNI(close)(JNIEnv *env, jobject self, jlong model) {
    tinyasr_free((tinyasr_models *)(intptr_t)model);
}
