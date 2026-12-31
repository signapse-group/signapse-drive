// Android x86_64 Lab only. Only advise this package's read-only model mapping.
// The calling worker must join the reclaimer before closing its ORT session.
typedef __SIZE_TYPE__ Size;
typedef struct FileHandle FileHandle;
extern FileHandle *fopen(const char *, const char *);
extern int fclose(FileHandle *);
extern char *fgets(char *, int, FileHandle *);
extern int sscanf(const char *, const char *, ...);
extern int strcmp(const char *, const char *);
extern int getpagesize(void);
extern int madvise(void *, Size, int);
extern int mprotect(void *, Size, int);
extern Size fread(void *, Size, Size, FileHandle *);
extern int memcmp(const void *, const void *, Size);
#define PROT_READ 1
#ifndef MODEL_BYTES
#define MODEL_BYTES 70210488UL
#endif
#define MADV_DONTNEED 4
#define JNI(name) __attribute__((visibility("default"))) int Java_com_signapse_drive_lab_WeightWindow_##name(void *env, void *instance)

static void *weights;
static Size length;

JNI(bindModel) {
    weights = 0;
    length = 0;
    const Size page = getpagesize();
    const Size expected = ((MODEL_BYTES + page - 1) / page) * page;
    FileHandle *maps = fopen("/proc/self/maps", "r");
    if (!maps) return -1;
    char line[2048], path[1024], perms[8];
    unsigned long start, end, offset, inode;
    int count = 0;
    while (fgets(line, sizeof line, maps)) {
        if (sscanf(line, "%lx-%lx %4s %lx %*s %lu %1023s",
                   &start, &end, perms, &offset, &inode, path) != 6) continue;
        if (offset || !inode || end <= start || end-start != expected ||
            start % page || (strcmp(perms,"r--p") && strcmp(perms,"rw-p"))) continue;
        if (strcmp(path, "/data/user/0/" STUDY "/files/wake.ort") &&
            strcmp(path, "/data/data/" STUDY "/files/wake.ort")) continue;
        weights = (void *)start;
        length = end - start;
        count++;
    }
    fclose(maps);
    if (count != 1) {
        weights = 0;
        length = 0;
        return -2;
    }
    // ORT creates a private writable mapping. Seal it before comparing
    // against the pinned file. Never discard private modifications.
    if (mprotect(weights,length,PROT_READ)) return -3;
    FileHandle *model = fopen("/data/data/" STUDY "/files/wake.ort","rb");
    if (!model) return -4;
    unsigned char chunk[32768];
    if (sizeof chunk % page) { fclose(model); return -6; }
    Size pos = 0;
    while (pos < MODEL_BYTES) {
        Size n = MODEL_BYTES - pos;
        if (n > sizeof chunk) n = sizeof chunk;
        if (fread(chunk,1,n,model)!=n || memcmp(chunk,(char *)weights+pos,n)) break;
        if (n==sizeof chunk && madvise((char *)weights+pos,n,MADV_DONTNEED)) break;
        pos += n;
    }
    fclose(model);
    if (pos != MODEL_BYTES) return -5;
    length = (pos/page)*page;
    return 1;
}

JNI(reclaim) {
    if (!weights || !length) return -1;
    return madvise(weights, length, MADV_DONTNEED);
}

JNI(unbindModel) {
    weights = 0;
    length = 0;
    return 0;
}
