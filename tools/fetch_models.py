"""Download GGUF model files that Docker publishes on Docker Hub under ai/ (OCI artifacts) and check each
file against its sha256 digest. Waits when Docker Hub's anonymous download limit is reached.

python tools/fetch_models.py models/ qwen3-0.6b=ai/qwen3:0.6B-Q4_K_M qwen2.5-0.5b=ai/qwen2.5:0.5B-F16 \
    granite4-350m=ai/granite-4.0-h-nano:350M-Q8_0 smollm2-360m=ai/smollm2:360M-Q4_K_M
"""
import hashlib, json, os, sys, time, urllib.request, urllib.error, ssl

WANT = [a.split("=") for a in sys.argv[2:]]  # name=repo:tag
OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
ctx = ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"]) if os.environ.get("SSL_CERT_FILE") else None

def get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    return urllib.request.urlopen(req, timeout=120, context=ctx)

def token(repo):
    return json.load(get(f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull"))["token"]

ACCEPT = ", ".join(["application/vnd.oci.image.manifest.v1+json", "application/vnd.oci.image.index.v1+json",
                    "application/vnd.docker.distribution.manifest.v2+json"])

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

deadline = time.time() + 3 * 3600
for name, ref in WANT:
    repo, tag = ref.split(":")
    dest = f"{OUT}/{name}.gguf"
    if os.path.exists(dest):
        log("have", dest); continue
    while True:
        t = token(repo)
        h = {"Authorization": f"Bearer {t}", "Accept": ACCEPT}
        try:
            m = json.load(get(f"https://registry-1.docker.io/v2/{repo}/manifests/{tag}", h))
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and time.time() < deadline:
                log(ref, "rate limited, waiting 90 s"); time.sleep(90); continue
            log(ref, "failed", e.code, e.read()[:200]); sys.exit(1)
    json.dump(m, open(f"{OUT}/{name}.manifest.json", "w", encoding="utf-8"), indent=1)
    layers = [l for l in m.get("layers", []) if "gguf" in l.get("mediaType", "")]
    if not layers:
        log(ref, "no gguf layer; media types:", [l.get("mediaType") for l in m.get("layers", [])], m.get("mediaType")); sys.exit(1)
    layer = layers[0]
    log(ref, "downloading", layer["digest"], layer["size"], "bytes")
    r = get(f"https://registry-1.docker.io/v2/{repo}/blobs/{layer['digest']}", {"Authorization": f"Bearer {token(repo)}"})
    sha = hashlib.sha256()
    with open(dest + ".part", "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk); sha.update(chunk)
    if "sha256:" + sha.hexdigest() != layer["digest"]:
        log(ref, "digest mismatch"); os.remove(dest + ".part"); sys.exit(1)
    os.rename(dest + ".part", dest)
    log(ref, "ok", dest)
log("all done")
