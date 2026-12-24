"""Tell IndexNow search engines (Bing, Yandex, Seznam, Naver, Yep) about new and changed pages.

  python indexnow.py changed   pages changed by the last commit (run by the nightly workflow after it publishes)
  python indexnow.py all       every page in the sitemaps (run once, or from GitHub > Actions with "submit all" ticked)

Only pages listed in the sitemaps are sent, so noindex pages (admin, order, hill-station pages) never go out.
The key is public by design: build.py serves it at https://rentilla.in/<key>.txt so the engines can check the site is ours.
"""
import glob, json, os, re, subprocess, sys, urllib.request

INDEXNOW_KEY = "5b3cf3268ac7a7a3b3ca412cdb57f49a"   # also served by build.py at /<key>.txt

HOST = os.environ.get("RENTILLA_DOMAIN", "rentilla.in")
DOCS = "docs"
ENDPOINT = "https://api.indexnow.org/indexnow"

def sitemap_urls():
    urls = []
    for f in sorted(glob.glob(f"{DOCS}/sitemaps/*.xml")) or [f"{DOCS}/sitemap.xml"]:
        urls += re.findall(r"<loc>(https://[^<]+)</loc>", open(f, encoding="utf-8").read())
    return [u for u in urls if not u.endswith(".xml")]

def changed_urls(allowed):
    out = subprocess.run(["git", "diff", "--name-only", "HEAD~1", "HEAD", "--", DOCS], capture_output=True, text=True).stdout.split()
    urls = set()
    for f in out:
        if not f.endswith("index.html"): continue
        path = f[len(DOCS):-len("index.html")]          # docs/rent/agra/index.html -> /rent/agra/
        urls.add(f"https://{HOST}{path}")
    return [u for u in allowed if u in urls]

def submit(urls):
    for i in range(0, len(urls), 10000):
        body = json.dumps({"host": HOST, "key": INDEXNOW_KEY, "keyLocation": f"https://{HOST}/{INDEXNOW_KEY}.txt",
                           "urlList": urls[i:i + 10000]}).encode()
        req = urllib.request.Request(ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(f"IndexNow: sent {len(urls[i:i + 10000])} URLs, HTTP {r.status}")
        except urllib.error.HTTPError as e:   # 202 = accepted, key check pending; 403 = key not found; 422 = URL not on this host
            print(f"IndexNow: HTTP {e.code} {e.reason}: {e.read()[:300]!r}")

if __name__ == "__main__":
    mode = (sys.argv[1:] or ["changed"])[0]
    allowed = sitemap_urls()
    urls = allowed if mode == "all" else changed_urls(allowed)
    print(f"{len(allowed)} pages in the sitemaps; sending {len(urls)} ({mode})")
    if urls: submit(urls)
