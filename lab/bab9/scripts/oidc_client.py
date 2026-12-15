"""Klien browser minimal (stdlib) untuk menguji alur Authorization Code + PKCE lewat aplikasi Flask.
Cookie disimpan per host secara manual karena curl membuang cookie untuk *.localhost.
Password dibaca dari .env dan tidak pernah dicetak."""
import html, http.client, os, re, sys, urllib.parse

APP = "localhost:15000"


def load_env(path=os.path.join(os.path.dirname(__file__), "..", ".env")):
    env = {}
    for line in open(path):
        if "=" in line and not line.startswith("#"):
            k, v = line.rstrip("\n").split("=", 1)
            env[k] = v
    return env


class Browser:
    def __init__(self):
        self.cookies = {}  # host -> {name: value}

    def request(self, url, data=None, follow=True, headers=None):
        for _ in range(15):
            u = urllib.parse.urlsplit(url)
            host = u.netloc
            conn = http.client.HTTPConnection(u.hostname if u.hostname != "keycloak.localhost" else "127.0.0.1", u.port or 80, timeout=20)
            h = {"Host": host, "Cookie": "; ".join(f"{k}={v}" for k, v in self.cookies.get(host, {}).items())}
            h.update(headers or {})
            body = None
            if data is not None:
                body = urllib.parse.urlencode(data)
                h["Content-Type"] = "application/x-www-form-urlencoded"
            conn.request("POST" if data is not None else "GET", u.path + ("?" + u.query if u.query else ""), body, h)
            r = conn.getresponse()
            text = r.read().decode("utf-8", "replace")
            for sc in r.headers.get_all("Set-Cookie") or []:
                name, _, rest = sc.partition("=")
                val = rest.split(";")[0]
                if "Max-Age=0" in sc or val == "":
                    self.cookies.get(host, {}).pop(name, None)
                else:
                    self.cookies.setdefault(host, {})[name] = val
            loc = r.headers.get("Location")
            if follow and r.status in (301, 302, 303, 307) and loc:
                url, data = urllib.parse.urljoin(url, loc), None
                continue
            return r.status, text, loc, url
        raise RuntimeError("terlalu banyak redirect")

    def login(self, user, password):
        st, page, _, _ = self.request(f"http://{APP}/login")
        m = re.search(r'action="([^"]+)"', page)
        if not m:  # sesi SSO masih aktif: langsung kembali ke aplikasi
            return st
        st, page, _, final = self.request(html.unescape(m.group(1)), data={"username": user, "password": password})
        return st

    def get(self, path):
        st, text, loc, _ = self.request(f"http://{APP}{path}", follow=False)
        return st, text.strip(), loc


if __name__ == "__main__":
    env = load_env()
    for user, var in (("mahasiswa1", "MAHASISWA_PASSWORD"), ("adminlab", "ADMINLAB_PASSWORD")):
        b = Browser()
        b.login(user, env[var])
        print(f"user={user}")
        for p in ("/viewer", "/admin"):
            st, text, _ = b.get(p)
            print(f"  GET {p} -> HTTP {st} {text[:80] if st != 302 else '(redirect ke /login)'}")
