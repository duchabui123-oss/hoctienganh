# Chấm Sao Nhỏ (AI) bằng bộ câu hỏi cau-hoi.json. Chạy tay trong GitHub Actions (workflow "Đánh giá AI").
# Mỗi lần chạy tốn tối đa 60 lượt AI trong ngày (câu đã có trong bộ nhớ đệm thì không tốn).
# Nếu có secret TANM_USER/TANM_PASS (tài khoản quản trị) thì đăng nhập để không bị giới hạn lượt của khách.
import json, os, re, sys, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(HERE, "..", "..", "config.json"), encoding="utf8"))["supabase"]
URL, KEY = cfg["url"].rstrip("/"), cfg["key"]
DOMAIN = "hocvien.tienganhkhongkho.example"
LIMIT = int(os.environ.get("SO_CAU") or 0)

def post(path, body, tok=None):
    h = {"apikey": KEY, "Content-Type": "application/json", "Authorization": "Bearer " + (tok or KEY) if (tok or KEY.startswith("eyJ")) else None}
    h = {k: v for k, v in h.items() if v}
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode(), headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.loads(r.read().decode() or "null")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read().decode() or "null")
        except Exception: return e.code, None

tok = None
u, p = os.environ.get("TANM_USER", "").strip(), os.environ.get("TANM_PASS", "")
if u and p:
    st, j = post("/auth/v1/token?grant_type=password", {"email": u.lower() + "@" + DOMAIN, "password": p})
    tok = (j or {}).get("access_token")
    print("Đăng nhập quản trị:", "được" if tok else "KHÔNG được (chạy như khách)")

qs = json.load(open(os.path.join(HERE, "cau-hoi.json"), encoding="utf8"))["cau"]
if LIMIT: qs = qs[:LIMIT]
EM = re.compile(r"(^|[\s,.(“\"])(em|Em|con|Con)(?=[\s,.!?:])")
rows, ok_n, fail_n, err_n = [], 0, 0, 0
for i, c in enumerate(qs, 1):
    st, j = post("/functions/v1/api", {"a": "ask", "q": c["q"], "kind": c["kind"], "hint": [], "to": c.get("to", "")}, tok)
    a = ((j or {}).get("a") or "") if st == 200 and (j or {}).get("ok") else ""
    if not a:
        err_n += 1; msg = (j or {}).get("error") or ("HTTP %s" % st) if st != 200 or not (j or {}).get("ok") else "AI không trả lời"
        rows.append((i, c, "LỖI", msg, "")); print(f"{i:2}. LỖI   {c['q']} → {msg}")
        if st == 429: print("Hết lượt, dừng."); break
        continue
    low = a.lower().replace("’", "'")
    miss = [g for g in c.get("can", []) if not any(x.lower() in low for x in g)]
    bad = [x for x in c.get("khong", []) if x.lower() in low]
    warn = "gọi người học là em/con" if EM.search(a) else ""
    good = not miss and not bad
    ok_n += good; fail_n += not good
    why = "; ".join(["thiếu: " + " / ".join(g) for g in miss] + ["có từ không nên có: " + x for x in bad])
    rows.append((i, c, "ĐẠT" if good else "CHƯA ĐẠT", why, warn))
    print(f"{i:2}. {'ĐẠT  ' if good else 'CHƯA '} {c['q']}" + (f" → {why}" if why else "") + (f" ⚠ {warn}" if warn else ""))
    if not good: print("     AI: " + a.replace("\n", " ")[:300])
    time.sleep(1.2)

n = ok_n + fail_n
out = [f"# Đánh giá Sao Nhỏ ({time.strftime('%d/%m/%Y %H:%M', time.gmtime(time.time() + 7 * 3600))} giờ VN)", "",
       f"**Đạt {ok_n}/{n} câu ({round(ok_n * 100 / n) if n else 0}%)**, lỗi kết nối hoặc không trả lời: {err_n}.", "",
       "| # | Loại | Câu gửi | Kết quả | Ghi chú |", "|---|---|---|---|---|"]
for i, c, r, why, warn in rows:
    out.append(f"| {i} | {'Sửa câu' if c['kind'] == 'fix' else 'Dịch'} | {c['q']} | {r} | {' '.join(x for x in [why, warn] if x)} |")
md = "\n".join(out)
open(os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "danh-gia-ai.md"), "w", encoding="utf8").write(md)
if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8").write(md + "\n")
print("\n" + md.split("\n")[2])
