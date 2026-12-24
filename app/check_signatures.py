from pathlib import Path
import re, tempfile,subprocess
from asn1crypto import cms
raw=Path('测试记录/签署2.pdf').read_bytes()
ranges=re.findall(rb'/ByteRange\s*\[\s*0\s+(\d+)\s+(\d+)\s+(\d+)\s*\]',raw)
assert len(ranges)==2
with tempfile.TemporaryDirectory() as tmp:
    for i,row in enumerate(ranges):
        a,b,c=map(int,row)
        signed=raw[:a]+raw[b:b+c]
        sig=cms.ContentInfo.load(bytes.fromhex(raw[a+1:b-1].decode())).dump()
        p=Path(tmp)/'sig.der';p.write_bytes(sig)
        q=Path(tmp)/'content.bin';q.write_bytes(signed)
        verify=['openssl','cms','-verify','-binary','-inform','DER','-in',str(p),'-noverify','-content',str(q),'-out','NUL']
        r=subprocess.run(verify,capture_output=True)
        print(i+1,r.stderr.decode());assert r.returncode==0
        q.write_bytes(b'X'+signed[1:])
        assert subprocess.run(verify,capture_output=True).returncode!=0
print('OpenSSL CMS integrity: 2 PASS, modified data rejected. Trust chain not checked.')
