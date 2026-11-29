#ifndef RENV_EMBED_NATIVE_H
#define RENV_EMBED_NATIVE_H
#include <stddef.h>
int native_init(void);
int native_answer(int input);
int native_dll_path(int index, char *out, size_t size);
#endif
