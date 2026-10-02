/* The SDK CRT invokes main directly. Route normal returns through C++ cleanup. */
#include <stdlib.h>
extern int __real_main(int,char **);
int __wrap_main(int argc,char **argv) { exit(__real_main(argc,argv)); }
