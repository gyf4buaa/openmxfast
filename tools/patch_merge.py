"""Apply only to the named upstream revision, in a separate checkout."""
from pathlib import Path
import re,sys,hashlib,difflib
base=Path(sys.argv[1])
p=base/'source'/'OutData.c'
original=p.read_bytes().decode()
if hashlib.sha256(p.read_bytes()).hexdigest()!='733cdc017a911148a050d5b071ce6a43ec6cad7dde2a3e9e66855eed80854194':
 raise ValueError('Expected unmodified OutData.c at 5cc04fd')
src=original.replace('#define system_call_flag   0','#define system_call_flag   0\n'+Path(__file__).with_name('block_merge.h').read_text())
# The DOS concatenation is separate. Restrict the edit to three grid paths.
i=src.index('static void Print_CubeData(FILE *fp, char fext[], double *data0')
s,n=re.subn(r'for \(c=getc\(fp2\); c!=EOF; c=getc\(fp2\)\) +putc\(c,fp1\);',r'p15_append(fp2,fp1,operate1);',src[i:])
if n!=3:raise ValueError('Expected three output loops')
src=src[:i]+s
diff=''.join(difflib.unified_diff(original.splitlines(True),src.splitlines(True),fromfile='a/source/OutData.c',tofile='b/source/OutData.c'))
if diff.encode()!=Path(__file__).with_name('block_merge.patch').read_bytes():
 raise ValueError('Patch mismatch. Check line endings.')
print('OutData.c original',hashlib.sha256(original.encode()).hexdigest())
if '--apply' in sys.argv:p.write_bytes(src.encode())
