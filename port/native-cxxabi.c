/* Bounded no-exceptions C++ runtime: static guards and finalizers. */
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <pthread.h>
void *__dso_handle = &__dso_handle;
static pthread_mutex_t mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition=PTHREAD_COND_INITIALIZER;
struct pending { uint64_t *guard; pthread_t owner; struct pending *next; };
static struct pending *pending;
static void lock(void) { if(pthread_mutex_lock(&mutex))abort(); }
static void unlock(void) { if(pthread_mutex_unlock(&mutex))abort(); }
int __cxa_guard_acquire(uint64_t *guard) {
    lock();
    for(;;) {
        if(__atomic_load_n((unsigned char *)guard,__ATOMIC_ACQUIRE)) { unlock();return 0; }
        struct pending *p=pending;
        while(p && p->guard!=guard)p=p->next;
        if(!p) {
            p=malloc(sizeof *p);if(!p)abort();
            *p=(struct pending){guard,pthread_self(),pending};pending=p;
            unlock();return 1;
        }
        if(pthread_equal(p->owner,pthread_self()))abort(); // recursive initialization
        if(pthread_cond_wait(&condition,&mutex))abort();
    }
}
static void finish(uint64_t *guard,int completed) {
    lock();struct pending **p=&pending;
    while(*p && (*p)->guard!=guard)p=&(*p)->next;
    if(!*p || !pthread_equal((*p)->owner,pthread_self()))abort();
    struct pending *old=*p;*p=old->next;free(old);
    if(completed)__atomic_store_n((unsigned char *)guard,1,__ATOMIC_RELEASE);
    if(pthread_cond_broadcast(&condition))abort();unlock();
}
void __cxa_guard_release(uint64_t *guard) { finish(guard,1); }
void __cxa_guard_abort(uint64_t *guard) { finish(guard,0); }
struct finalizer { void (*function)(void *); void *arg,*dso; struct finalizer *next; };
static struct finalizer *finalizers;
int __cxa_atexit(void (*function)(void *),void *arg,void *dso) {
    struct finalizer *f=malloc(sizeof *f);if(!f)return -1;
    lock();*f=(struct finalizer){function,arg,dso,finalizers};finalizers=f;unlock();return 0;
}
struct cfinalizer { void (*function)(void); };
static void call_cfinalizer(void *arg) {
    struct cfinalizer *f=arg;
    void (*function)(void)=f->function;
    free(f);function();
}
int atexit(void (*function)(void)) {
    struct cfinalizer *f=malloc(sizeof *f);if(!f)return -1;
    f->function=function;
    if(__cxa_atexit(call_cfinalizer,f,NULL)) { free(f);return -1; }
    return 0;
}
void __cxa_finalize(void *dso) {
    for(;;) {
        lock();struct finalizer **f=&finalizers;
        while(*f && dso && (*f)->dso!=dso)f=&(*f)->next;
        if(!*f) { unlock();return; }
        struct finalizer *old=*f;*f=old->next;unlock();
        old->function(old->arg);free(old);
    }
}
_Noreturn void exit(int status) { __cxa_finalize(NULL);fflush(NULL);_Exit(status); }
_Noreturn void __cxa_pure_virtual(void) { abort(); }
