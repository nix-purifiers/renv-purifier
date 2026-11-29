#define _GNU_SOURCE
#define CSTACK_DEFNS
#include <pthread.h>
#include <stdint.h>
#include <Rembedded.h>
#include <Rinterface.h>
#include <Rinternals.h>
#include <R_ext/Parse.h>
#include <stdlib.h>
#include <limits.h>
#include <string.h>
static int initialized;
static pthread_t owner;

static int evaluate_truth(const char *program) {
  ParseStatus status;
  int error = 0;
  SEXP text = PROTECT(Rf_mkString(program));
  SEXP parsed = PROTECT(R_ParseVector(text, -1, &status, R_NilValue));
  int ok = 0;
  if (status == PARSE_OK && XLENGTH(parsed) == 1) {
    SEXP value = PROTECT(R_tryEval(VECTOR_ELT(parsed, 0), R_GlobalEnv, &error));
    ok = !error && TYPEOF(value) == LGLSXP && XLENGTH(value) == 1 && LOGICAL(value)[0] == TRUE;
    UNPROTECT(1);
  }
  UNPROTECT(2);
  return ok;
}
int native_init(void) {
  static char *args[] = {"renv-embedded", "--vanilla", "--silent", "--no-save", 0};
  if (initialized || setenv("R_HOME", SDK_HOME, 1) != 0) return -1;
  if (setenv("R_LIBS_SITE", RENV_PROJECT_LIBRARIES, 1)
      || setenv("R_LIBS_USER", "", 1) || setenv("R_LIBS", "", 1))
    return -1;
  R_SignalHandlers = 0;
  pthread_attr_t attributes;
  if (pthread_getattr_np(pthread_self(), &attributes)) return -1;
  void *stack_base;
  size_t stack_size;
  int stack_error = pthread_attr_getstack(&attributes, &stack_base, &stack_size);
  pthread_attr_destroy(&attributes);
  if (stack_error || stack_size < 128 * 1024 ||
      Rf_initialize_R(4, args) < 0) return -1;
  R_CStackStart = (uintptr_t)stack_base + stack_size;
  R_CStackLimit = stack_size - 64 * 1024;
  setup_Rmainloop();
  owner = pthread_self();
  initialized = 1;
  return evaluate_truth("{ requireNamespace('hello', quietly=TRUE) }") ? 0 : -1;
}
int native_answer(int input) {
  if (!initialized || !pthread_equal(owner, pthread_self()) || input > INT_MAX - 42) return -1;
  const char *call = "{ r <- hello::hello('you'); gc(); identical(r$json, '{\"hello\":\"you\"}') && identical(r$glue, 'Hello, you') && identical(r$size, '1.34 kB') && r$generic }";
  return evaluate_truth(call) ? input + 42 : -1;
}

int native_dll_path(int index, char *out, size_t size) {
  static const char *programs[] = {
    "getLoadedDLLs()[['jsonlite']][['path']]",
    "getLoadedDLLs()[['xml2']][['path']]",
    "getLoadedDLLs()[['openssl']][['path']]",
  };
  if (!initialized || !pthread_equal(owner, pthread_self()) || index < 0 || index > 2 || !out)
    return -1;
  ParseStatus status;
  int error = 0, copied = -1;
  SEXP text = PROTECT(Rf_mkString(programs[index]));
  SEXP parsed = PROTECT(R_ParseVector(text, -1, &status, R_NilValue));
  if (status == PARSE_OK && XLENGTH(parsed) == 1) {
    SEXP value = PROTECT(R_tryEval(VECTOR_ELT(parsed, 0), R_GlobalEnv, &error));
    if (!error && TYPEOF(value) == STRSXP && XLENGTH(value) == 1) {
      const char *path = CHAR(STRING_ELT(value, 0));
      size_t length = strlen(path);
      if (length < size) {
        memcpy(out, path, length + 1);
        copied = 0;
      }
    }
    UNPROTECT(1);
  }
  UNPROTECT(2);
  return copied;
}
