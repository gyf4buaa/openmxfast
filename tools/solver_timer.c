/* Optional diagnostic for OpenMX compiled with the 64-bit cuSOLVER DN interface.
 * Compile with cc -O2 -shared -fPIC solver_timer.c -ldl -o solver_timer.so.
 * Logs requested order, eigenvalue limits, dtype, workspace and synchronized times.
 * No changes to operands, algorithm, workspace or solver status. For profiling only.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <time.h>
typedef void *ptr;
typedef int64_t i64;
typedef struct {
  ptr s, a, b; int ok; double t;
  int (*rec)(ptr,ptr), (*sync)(ptr), (*elapsed)(float*,ptr,ptr), (*destroy)(ptr);
} stamp;
static double now(void){
  struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t);
  return t.tv_sec + t.tv_nsec*1.e-9;
}
static void *lookup(const char *name) {
  void *f=dlsym(RTLD_NEXT,name);
  if(!f){fprintf(stderr,"Timer cannot resolve %s\n",name);abort();}
  return f;
}
static stamp begin(ptr h) {
  stamp p={0};
  int (*getstream)(ptr,ptr*)=dlsym(RTLD_NEXT,"cusolverDnGetStream");
  int (*create)(ptr*)=dlsym(RTLD_NEXT,"cudaEventCreate");
  p.rec=dlsym(RTLD_NEXT,"cudaEventRecord");
  p.sync=dlsym(RTLD_NEXT,"cudaEventSynchronize");
  p.elapsed=dlsym(RTLD_NEXT,"cudaEventElapsedTime");
  p.destroy=dlsym(RTLD_NEXT,"cudaEventDestroy");
  if(create && getstream && p.rec && p.sync && p.elapsed && p.destroy)
    p.ok=!getstream(h,&p.s) && !create(&p.a) && !create(&p.b) && !p.rec(p.a,p.s);
  p.t=now();
  return p;
}
static void end(stamp p,int st,int type,i64 n,i64 il,i64 iu,size_t bytes,int part) {
  double host_ms=(now()-p.t)*1000;
  float stream_ms=-1;
  if(st==0 && p.ok && !p.rec(p.b,p.s) && !p.sync(p.b))
    if(p.elapsed(&stream_ms,p.a,p.b))stream_ms=-1;
  if(p.a)p.destroy(p.a);
  if(p.b)p.destroy(p.b);
  const char *rank=getenv("OMPI_COMM_WORLD_RANK");
  fprintf(stdout,"G4EIG rank=%s api=%s type=%d n=%ld il=%ld iu=%ld dbytes=%zu host_ms=%.6f stream_ms=%.6f status=%d\n",
    rank?rank:"?",part?"Xsyevdx":"Xsyevd",type,(long)n,(long)il,(long)iu,bytes,host_ms,stream_ms,st);
  fflush(stdout);
}
int cusolverDnXsyevdx(ptr h,ptr p,int j,int r,int u,i64 n,int ty,ptr A,i64 lda,ptr vl,ptr vu,i64 il,i64 iu,
     i64 *m,int wty,ptr w,int ct,ptr dw,size_t db,ptr hw,size_t hb,int *info) {
  __typeof__(&cusolverDnXsyevdx) f=lookup("cusolverDnXsyevdx");
  stamp t=begin(h);
  int st=f(h,p,j,r,u,n,ty,A,lda,vl,vu,il,iu,m,wty,w,ct,dw,db,hw,hb,info);
  end(t,st,ty,n,il,iu,db,1);
  return st;
}
int cusolverDnXsyevd(ptr h,ptr p,int j,int u,i64 n,int ty,ptr A,i64 lda,int wty,ptr w,int ct,
     ptr dw,size_t db,ptr hw,size_t hb,int *info) {
  __typeof__(&cusolverDnXsyevd) f=lookup("cusolverDnXsyevd");
  stamp t=begin(h);
  int st=f(h,p,j,u,n,ty,A,lda,wty,w,ct,dw,db,hw,hb,info);
  end(t,st,ty,n,1,n,db,0);
  return st;
}
