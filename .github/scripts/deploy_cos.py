"""Sync the site to Tencent Cloud COS (mainland hosting for lidesheng.art) and refresh the CDN.
Incremental: only files whose MD5 differs from the object's ETag are uploaded; objects no longer in the repo are deleted.
Needs repository secrets TENCENT_SECRET_ID, TENCENT_SECRET_KEY, COS_BUCKET (e.g. lidesheng-1250000000), COS_REGION (e.g. ap-guangzhou)."""
import hashlib, mimetypes, os, subprocess, sys

sid, skey = os.environ.get('TENCENT_SECRET_ID'), os.environ.get('TENCENT_SECRET_KEY')
bucket, region = os.environ.get('COS_BUCKET'), os.environ.get('COS_REGION')
if not all([sid, skey, bucket, region]):
    print('::warning::Tencent Cloud COS secrets not configured - nothing was uploaded to COS.'); sys.exit(0)

from qcloud_cos import CosConfig, CosS3Client
cos = CosS3Client(CosConfig(Region=region, SecretId=sid, SecretKey=skey, Scheme='https'))

SKIP_PREFIX = ('.github/', '.git', '.claude/')
files = [f for f in subprocess.check_output(['git', 'ls-files', '-z']).decode().split('\0') if f and not f.startswith(SKIP_PREFIX)]
mimetypes.add_type('image/webp', '.webp'); mimetypes.add_type('video/mp4', '.mp4'); mimetypes.add_type('text/plain', '.txt')

remote, marker = {}, ''
while True:
    r = cos.list_objects(Bucket=bucket, Marker=marker, MaxKeys=1000)
    for o in r.get('Contents', []): remote[o['Key']] = o['ETag'].strip('"')
    if r.get('IsTruncated') != 'true': break
    marker = r['NextMarker']

def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''): h.update(chunk)
    return h.hexdigest()

up = 0
for f in files:
    if remote.get(f) == md5(f): continue
    ctype = mimetypes.guess_type(f)[0] or 'application/octet-stream'
    if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json', 'image/svg+xml'): ctype += '; charset=utf-8'
    cache = 'no-cache' if f.endswith('.html') else 'public, max-age=86400'
    with open(f, 'rb') as fh:
        cos.put_object(Bucket=bucket, Key=f, Body=fh, ContentType=ctype, CacheControl=cache)
    up += 1; print('uploaded', f)
gone = [k for k in remote if k not in set(files)]
for k in gone: cos.delete_object(Bucket=bucket, Key=k); print('deleted', k)
print(f'{up} uploaded, {len(gone)} deleted, {len(files)} files in site')

if up or gone:
    try:
        from tencentcloud.common import credential
        from tencentcloud.cdn.v20180606 import cdn_client, models
        c = cdn_client.CdnClient(credential.Credential(sid, skey), '')
        req = models.PurgePathCacheRequest(); req.Paths = ['https://lidesheng.art/', 'https://www.lidesheng.art/']; req.FlushType = 'flush'
        print('CDN refresh task:', c.PurgePathCache(req).TaskId)
    except Exception as e:
        print('CDN refresh skipped:', e)
