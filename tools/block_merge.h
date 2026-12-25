/* P15, a bounded-memory copy of a rank's output fragment, on the host rank.
   Filenames, file modes, MPI order, data formatting and unlinks stay in OutData.c.
   The 'verify' path reopens the destination and checks every newly appended byte. */
#include <errno.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

static void p15_io_abort(const char *path, const char *where)
{
  fprintf(stderr,"P15_MERGE error in %s for %s (errno=%d)\n",where,path,errno);
  MPI_Abort(mpi_comm_level1,91);
  abort();
}
static void p15_append(FILE *src, FILE *dst, const char *path)
{
  const char *setting=getenv("P15_MERGE");
  const int verify=setting && !strcmp(setting,"verify");
  const int legacy=setting && !strcmp(setting,"legacy");
  const size_t block=256u*1024u;
  unsigned char *buf=legacy ? NULL : (unsigned char *)malloc(block);
  size_t n,done,total=0;
  long start=verify ? ftell(dst) : 0;
  double t=MPI_Wtime();
  if (buf) {
    while ((n=fread(buf,1,block,src))!=0) {
      for (done=0;done<n;) {
        size_t w=fwrite(buf+done,1,n-done,dst);
        if (!w) p15_io_abort(path,"write");
        done+=w;
      }
      total+=n;
    }
  } else {
    int ch;
    while ((ch=getc(src))!=EOF) {
      if (putc(ch,dst)==EOF) p15_io_abort(path,"putc");
      total++;
    }
  }
  if (ferror(src)||ferror(dst)||fflush(dst)) p15_io_abort(path,"flush/read");
  t=MPI_Wtime()-t;
  if (verify) {
    FILE *readback=fopen(path,"rb");
    unsigned char *copy=(unsigned char *)malloc(block);
    size_t verified=0;
    if (!buf||!copy||!readback||start<0||fseek(readback,start,SEEK_SET)||fseek(src,0,SEEK_SET))
      p15_io_abort(path,"reopen");
    while ((n=fread(buf,1,block,src))!=0) {
      if (fread(copy,1,n,readback)!=n||memcmp(copy,buf,n)!=0)
        p15_io_abort(path,"contents");
      verified+=n;
    }
    if (verified!=total||ferror(src)||getc(readback)!=EOF||ferror(readback))
      p15_io_abort(path,"length");
    fclose(readback);
    free(copy);
  }
  free(buf);
  if (setting) printf("P15_MERGE mode=%s bytes=%zu seconds=%.9f checked=%d path=%s\n",
                      setting,total,t,verify,path);
}
