# Chạy trên GitHub Actions SAU seo_build.py, chỉ sửa bản sắp đăng (không đổi index.html trong kho).
# Tách 2 khối dữ liệu lớn (bài học site-data ~5 MB, câu hỏi quiz-data ~6 MB) ra tệp riêng data/*.json:
#  - index.html còn khoảng 2 MB (Google đọc trọn, mở nhanh hơn),
#  - tên tệp dữ liệu mang mã băm nội dung: sửa bài nào thì chỉ tệp bài học đổi, tệp câu hỏi vẫn dùng bản đã lưu trên máy.
# Trang chờ tải xong cả hai tệp (song song) rồi mới chạy mã trang, nên mã trang không phải đổi gì.
import hashlib, json, os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
s = open(SRC, encoding='utf8').read()
if 'id="site-loader"' in s:
    print('index.html đã tách rồi, bỏ qua.'); sys.exit(0)

os.makedirs('data', exist_ok=True)
for f in os.listdir('data'):
    if re.fullmatch(r'(site|quiz)-[0-9a-f]{10}\.json|app-[0-9a-f]{10}\.js', f): os.remove(os.path.join('data', f))

srcs = {}
for key, sid in (('site', 'site-data'), ('quiz', 'quiz-data')):
    m = re.search(r'<script type="application/json" id="' + sid + r'">(.*?)</script>', s, re.S)
    if not m: sys.exit('Không thấy khối ' + sid)
    txt = m.group(1)
    json.loads(txt)                                     # dữ liệu phải hợp lệ trước khi đăng
    name = 'data/' + key + '-' + hashlib.sha256(txt.encode('utf8')).hexdigest()[:10] + '.json'
    open(name, 'w', encoding='utf8').write(txt)
    srcs[sid] = name
    s = s[:m.start()] + '<script type="application/json" id="' + sid + '"></script>' + s[m.end():]
    print(sid, '→', name, round(len(txt.encode('utf8')) / 1e6, 2), 'MB')

rel = re.search(r'"release":\s*\{"v":\s*"([^"]+)"', open(srcs['site-data'], encoding='utf8').read())
rel = rel.group(1) if rel else ''

# mã trang (khoảng 1,7 MB) cũng ra tệp riêng data/app-….js: đổi mã thì người học mới phải tải lại phần này
i = s.find('<script id="site-js">')
if i < 0: sys.exit('Không thấy <script id="site-js">')
k = s.find('</script>', i)
code = s[i + len('<script id="site-js">'):k]
app = 'data/app-' + hashlib.sha256(code.encode('utf8')).hexdigest()[:10] + '.js'
open(app, 'w', encoding='utf8').write(code)
srcs['site-js'] = app
print('site-js →', app, round(len(code.encode('utf8')) / 1e6, 2), 'MB')
s = s[:i] + '<script id="site-js" type="text/plain"></script>' + s[k + len('</script>'):]
j = s.find('</script>', i) + len('</script>')
LOADER = '''<script id="site-loader">/* "release": {"v": "%s"} */
(function(){
  var S = %s, js = document.getElementById("site-js");
  function fail(){
    var a = document.getElementById("app") || document.body, d = document.createElement("div");
    d.style.cssText = "max-width:560px;margin:60px auto;padding:24px;font:16px/1.5 system-ui,sans-serif;text-align:center";
    d.innerHTML = '<p style="font-size:40px;margin:0">📶</p><p><b>Chưa tải được nội dung bài học.</b><br>Bạn kiểm tra mạng rồi bấm tải lại nhé.</p><button style="font:inherit;padding:10px 18px;border-radius:12px;border:0;background:#2747C9;color:#fff" onclick="location.reload()">Tải lại trang</button>';
    a.appendChild(d);
  }
  // tên tệp mang 10 ký tự đầu mã SHA-256 của nội dung: kiểm tra lại, tệp bị sửa lén (khác index.html) thì không chạy
  function sha(t){ var c = window.crypto && crypto.subtle; if(!c || !window.TextEncoder) return Promise.resolve(null);
    return c.digest("SHA-256", new TextEncoder().encode(t)).then(function(b){ return Array.prototype.map.call(new Uint8Array(b), function(x){ return ("0" + x.toString(16)).slice(-2); }).join(""); }); }
  function get(u){ return fetch(u).then(function(r){ if(!r.ok) throw new Error(r.status); return r.text(); }).then(function(t){
    return sha(t).then(function(h){ var want = (u.match(/-([0-9a-f]{10})\\.[a-z]+$/) || [])[1]; if(h && want && h.slice(0, 10) !== want) throw new Error("hash"); return t; }); }); }
  Promise.all([get(S["site-data"]), get(S["quiz-data"]), get(S["site-js"])]).then(function(t){
    document.getElementById("site-data").textContent = t[0];
    document.getElementById("quiz-data").textContent = t[1];
    js.textContent = t[2];                       // giữ trong #site-js như trước (chức năng tải file index.html của Quản trị đọc lại khối này)
    var run = document.createElement("script"); run.textContent = t[2];
    js.removeAttribute("type");
    document.body.appendChild(run);
  }).catch(fail);
})();</script>''' % (rel, json.dumps(srcs))
s = s[:j] + LOADER + s[j:]
# tải trước hai tệp dữ liệu ngay từ phần đầu trang (song song với phông, ảnh)
pre = ''.join('<link rel="preload" href="' + u + '" as="fetch" crossorigin="anonymous">' for u in srcs.values())
s = s.replace('</head>', pre + '</head>', 1)
open(SRC, 'w', encoding='utf8').write(s)
print('index.html còn', round(len(s.encode('utf8')) / 1e6, 2), 'MB; bản', rel)
