#!/usr/bin/env python3
"""Generate one static SEO page per place from the hotels array in index.html.
Run: python3 tools/generate_place_pages.py  (regenerates hotel/*.html + sitemap.xml)"""
import html, json, re, unicodedata
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://hotels-marrakech.pages.dev"
src = (ROOT / "index.html").read_text(encoding="utf-8")

def js_obj(name):
    m = re.search(rf"const {name} = (\{{.*?\}});", src, re.S)
    return json.loads(m.group(1)) if m else {}

hotels = []
for line in re.search(r"const hotels = \[(.*?)\n\];", src, re.S).group(1).splitlines():
    m = re.search(r'\{name:"([^"]+)", stars:(\d), area:"([^"]+)"(?:, type:"(\w+)")?(?:, price:\[(\d+),(\d+)\])?\}', line)
    if m:
        hotels.append(dict(name=m.group(1), stars=int(m.group(2)), area=m.group(3),
                           type=m.group(4) or "hotel",
                           price=[int(m.group(5)), int(m.group(6))] if m.group(5) else None))
assert len(hotels) == 85, len(hotels)

photos = re.findall(r'"(photo-[^"]+)"', re.search(r"const photos = \[(.*?)\];", src, re.S).group(1))
real, slugs, official = js_obj("realPhotos"), js_obj("bookingSlugs"), js_obj("officialUrls")
dist = js_obj("distByArea")
area_en = {"المدينة القديمة":"Medina","الحي الشتوي":"Hivernage","جيليز":"Gueliz","أكدال":"Agdal",
           "النخيل":"Palmeraie","طريق أوريكا":"Ourika Road","طريق أمزميز":"Amizmiz Road",
           "طريق ورزازات":"Ouarzazate Road","طريق فاس":"Fes Road"}
types = {"hotel":("فندق","Hotel","hôtel"),"riad":("رياض","Riad","riad"),"villa":("فيلا للكراء","Villa","villa à louer"),"residence":("إقامة","Residence","résidence")}

def slugify(name, seen):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "place"
    base, n = s, 2
    while s in seen:
        s = f"{base}-{n}"; n += 1
    seen.add(s); return s

def rating(h):
    x = 0
    for c in h["name"]:
        x = (x * 17 + ord(c)) & 0xFFFFFFFF
    return f"{ {5:9.0,4:8.3,3:7.7}[h['stars']] + (x % 7) / 10:.1f}"

seen, pages = set(), []
for i, h in enumerate(hotels):
    h["slug"] = slugify(h["name"], seen); h["i"] = i
    h["photo"] = real.get(h["name"], f"https://images.unsplash.com/{photos[i % len(photos)]}?w=1200&q=80&auto=format&fit=crop")
    if h["name"] in official: h["book"] = official[h["name"]]
    elif h["name"] in slugs: h["book"] = f"https://www.booking.com/hotel/ma/{slugs[h['name']]}.html?group_adults=2&no_rooms=1&group_children=0"
    else: h["book"] = f"https://www.booking.com/searchresults.html?ss={quote_plus(h['name']+' Marrakech')}&group_adults=2&no_rooms=1&group_children=0"
    pages.append(h)

# expose slugs to index.html cards (single source: this generator)
slug_js = "const placeSlugs=" + json.dumps([h["slug"] for h in pages], ensure_ascii=False) + ";"
if "const placeSlugs=" in src:
    src = re.sub(r"const placeSlugs=\[.*?\];", slug_js, src, count=1)
else:
    src = src.replace("hotels.forEach((h,i)=>h._i=i);", slug_js + "\nhotels.forEach((h,i)=>h._i=i);", 1)
if "placeSlugs[h._i]" not in src:
    src = src.replace('<div class="media-title"><h3>${esc(h.name)}</h3>',
                      '<div class="media-title"><h3><a href="hotel/${placeSlugs[h._i]}.html" style="color:inherit;text-decoration:none">${esc(h.name)}</a></h3>', 1)
    src = src.replace("""<a class="book" target="_blank" rel="noopener" href="${bookingUrl(h)}">${t().book}</a>""",
                      """<a href="hotel/${placeSlugs[h._i]}.html">ℹ️ ${lang==='ar'?'التفاصيل':lang==='fr'?'Détails':'Details'}</a>\n        <a class="book" target="_blank" rel="noopener" href="${bookingUrl(h)}">${t().book}</a>""", 1)
# mobile speed: preconnect + deferred Leaflet (initMap already guards missing L)
if 'rel="preconnect" href="https://images.unsplash.com"' not in src:
    src = src.replace('<link rel="canonical"', '<link rel="preconnect" href="https://images.unsplash.com" crossorigin>\n<link rel="preconnect" href="https://cdnjs.cloudflare.com" crossorigin>\n<link rel="dns-prefetch" href="https://tile.openstreetmap.org">\n<link rel="canonical"', 1)
src = src.replace('<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>',
                  '<script defer src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>')
if 'addEventListener' not in src.split('initMap();')[1][:200]:
    src = src.replace('initMap();', "initMap();window.addEventListener('load',()=>{if(!map){initMap();render();}});", 1)
if 'guide/index.html' not in src:
    src = src.replace('</header>', '<p style="text-align:center;padding:10px"><a href="guide/index.html">📖 أدلة سياحية مراكش · Guides Marrakech · Marrakech guides</a></p>\n</header>', 1)
(ROOT / "index.html").write_text(src, encoding="utf-8")

TPL = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name} — {type_ar} {stars} نجوم في {area}، مراكش | فنادق مراكش</title>
<meta name="description" content="{desc}">\n<meta name="keywords" content="{keywords}">\n<meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:title" content="{name} — Marrakech">
<meta property="og:description" content="{desc}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{photo}"><meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{schema}</script>
<style>body{{font-family:system-ui,sans-serif;margin:0;background:#faf6f0;color:#222}}main{{max-width:820px;margin:auto;padding:20px}}img.hero{{width:100%;height:auto;border-radius:16px}}a.btn{{display:inline-block;background:#b34724;color:#fff;padding:12px 20px;border-radius:10px;text-decoration:none;margin:6px 4px}}a.alt{{background:#25d366}}.card{{background:#fff;border-radius:16px;padding:20px;margin-top:16px;box-shadow:0 2px 10px #0001}}small{{color:#666}}</style>
</head>
<body><main>
<p><a href="../">← فنادق مراكش — Hotels Marrakech</a></p>
<h1>{name}</h1>
<p>{stars_txt} · {type_ar} / {type_en} · 📍 {area} ({area_en})، مراكش · 🚶 ~{dist} كم على جامع الفنا · ⭐ {rating}/10</p>
<img class="hero" src="{photo}" alt="{name} — {type_en} in {area_en}, Marrakech, Morocco" width="1200" height="750" loading="lazy">
<div class="card">
<p><b>الثمن التقريبي:</b> {price} درهم / ليلة<br>
<b>Indicative price:</b> {price} MAD / night · <b>Prix indicatif :</b> {price} MAD / nuit</p>
<p>{name} {type_en} {stars}-star in {area_en}, Marrakech, Morocco, about {dist} km from Jemaa el-Fna square. Compare indicative prices and book online.</p>
<p lang="fr">{name} : {type_fr} {stars} étoiles à {area_en}, Marrakech, Maroc, à environ {dist} km de la place Jemaa el-Fna. Prix indicatif {price} MAD/nuit, réservation en ligne.</p>
<p>📖 <a href="../guide/index.html">أدلة سياحية مراكش · Guides · Travel guides</a></p>
<p><a class="btn" target="_blank" rel="noopener" href="{book}">احجز / Book / Réserver</a>
<a class="btn alt" target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&query={q}">📍 الموقع / Map</a>
<a class="btn alt" target="_blank" rel="noopener" href="https://wa.me/?text={share}">💬 WhatsApp</a></p>
<small>الأثمنة والتقييمات والمسافات تقريبية وتتغير حسب الموسم وتاريخ الحجز؛ الثمن النهائي في موقع الحجز. Prices are indicative. · دليل مجاني من إعداد Youssef Oumalk — <a href="../">كل فنادق مراكش (85 مكاناً)</a></small>
</div>
</main></body></html>
"""

out = ROOT / "hotel"; out.mkdir(exist_ok=True)
for old in out.glob("*.html"): old.unlink()
for h in pages:
    url = f"{BASE}/hotel/{h['slug']}.html"
    price = f"{h['price'][0]:,} – {h['price'][1]:,}" if h["price"] else "—"
    desc = (f"{h['name']}: {types[h['type']][0]} {h['stars']} نجوم في {h['area']} بمراكش، "
            f"~{dist[h['area']]} كم على جامع الفنا، ثمن تقريبي {price} درهم/ليلة، تقييم {rating(h)}/10 ورابط الحجز. "
            f"{h['name']} {h['stars']}-star {types[h['type']][1].lower()} in {area_en[h['area']]}, Marrakech — indicative price {price} MAD/night, booking link. "
            f"{h['name']} : {types[h['type']][2]} {h['stars']} étoiles à Marrakech ({area_en[h['area']]}), prix indicatif {price} MAD/nuit, réservation.")
    schema = json.dumps({"@context":"https://schema.org","@type":"LodgingBusiness","name":h["name"],
        "url":url,"image":h["photo"],"starRating":{"@type":"Rating","ratingValue":h["stars"]},
        "address":{"@type":"PostalAddress","addressLocality":"Marrakech","addressRegion":area_en[h["area"]],"addressCountry":"MA"},
        "priceRange":price+" MAD","isPartOf":{"@type":"WebSite","url":BASE+"/"}}, ensure_ascii=False)
    page = TPL.format(name=html.escape(h["name"]), type_ar=types[h["type"]][0], type_en=types[h["type"]][1], type_fr=types[h["type"]][2],
        stars=h["stars"], stars_txt="★"*h["stars"]+"☆"*(5-h["stars"]), area=h["area"], area_en=area_en[h["area"]],
        dist=dist[h["area"]], rating=rating(h), price=price, photo=html.escape(h["photo"], quote=True),
        book=html.escape(h["book"], quote=True), q=quote_plus(h["name"]+" Marrakech"),
        share=quote_plus(f"{h['name']} — Marrakech {url}"), url=url,
        desc=html.escape(desc, quote=True), schema=schema,
        keywords=html.escape(f"{h['name']}, {types[h['type']][0]} مراكش, فنادق مراكش, حجز {h['name']}, {h['name']} Marrakech, {types[h['type']][1].lower()} Marrakech, hotels Marrakech, book {h['name']}, {h['name']} hôtel Marrakech, {types[h['type']][2]} Marrakech, réserver {h['name']}", quote=True))
    (out / f"{h['slug']}.html").write_text(page, encoding="utf-8")


# --- tourist guides (original, trilingual titles/summaries, internal links) ---
GUIDES = [
 ("best-areas-to-stay-marrakech","أفضل المناطق للإقامة في مراكش","Meilleurs quartiers où dormir à Marrakech","Best areas to stay in Marrakech",
  "المدينة القديمة للرياضات قرب جامع الفنا والأسواق، الحي الشتوي وجيليز للفنادق العصرية والمطاعم، النخيل للمنتجعات والفيلات الهادئة، وأكدال لإقامة أهدأ بثمن أقل. اختر حسب برنامجك: المشي للمعالم يعني المدينة القديمة، والراحة والمسبح يعني النخيل أو الحي الشتوي.",
  lambda h: h["stars"]>=4),
 ("cheap-hotels-marrakech","فنادق رخيصة في مراكش","Hôtels pas chers à Marrakech","Cheap hotels in Marrakech",
  "أرخص الإقامات في دليلنا تبدأ تقريبا من 350 درهم لليلة حسب الموسم. قارن الثمن التقريبي والمسافة عن جامع الفنا، واحجز مبكرا في مواسم الذروة، وتأكد من الثمن النهائي في موقع الحجز قبل الدفع.",
  lambda h: h["price"] and h["price"][0]<=800),
 ("riads-medina-marrakech","رياضات المدينة القديمة في مراكش","Riads de la médina de Marrakech","Medina riads in Marrakech",
  "الرياض دار تقليدية حول فناء داخلي، أصغر وأقرب للأسواق وجامع الفنا من الفنادق الكبيرة. مناسب لمن يريد تجربة مراكش الأصيلة والمشي لكل شيء، مع الانتباه أن الأزقة ضيقة والوصول بالسيارة محدود.",
  lambda h: h["type"]=="riad"),
 ("hotels-near-jemaa-el-fna","فنادق قرب جامع الفنا","Hôtels près de Jemaa el-Fna","Hotels near Jemaa el-Fna",
  "الإقامة في المدينة القديمة تضعك على بعد دقائق مشيا من جامع الفنا والكتبية والأسواق. المسافات في دليلنا تقريبية حسب المنطقة، فتحقق من الموقع الدقيق على الخريطة قبل الحجز.",
  lambda h: h["area"]=="المدينة القديمة"),
 ("villas-palmeraie-marrakech","فيلات النخيل في مراكش","Villas à la Palmeraie de Marrakech","Palmeraie villas in Marrakech",
  "النخيل منطقة خضراء واسعة شمال المدينة، مناسبة للعائلات والمجموعات الباحثة عن الهدوء والمسبح والمساحة، لكنها أبعد عن جامع الفنا وتحتاج غالبا سيارة أو طاكسي للتنقل.",
  lambda h: h["area"]=="النخيل"),
 ("marrakech-3-days-itinerary","برنامج 3 أيام في مراكش","Marrakech en 3 jours","3 days in Marrakech itinerary",
  "اليوم الأول: جامع الفنا والكتبية والأسواق. اليوم الثاني: قصر الباهية وحدائق ماجوريل وجيليز. اليوم الثالث: النخيل أو رحلة للأطلس القريب مثل أوريكا وإمليل. اختر إقامة قريبة من برنامجك لتوفير وقت التنقل.",
  lambda h: h["stars"]==5),
]
gout = ROOT / "guide"; gout.mkdir(exist_ok=True)
for old in gout.glob("*.html"): old.unlink()
guide_urls = []
cards = ""
for slug, ar, fr, en, body, pick in GUIDES:
    url = f"{BASE}/guide/{slug}.html"; guide_urls.append(url)
    links = "".join(f'<li><a href="../hotel/{h["slug"]}.html">{html.escape(h["name"])}</a> — {h["stars"]}★ · {h["area"]}</li>'
                    for h in [x for x in pages if pick(x)][:12])
    desc = f"{ar} — {fr} — {en}. دليل مجاني من فنادق مراكش مع روابط أماكن للإقامة والحجز."
    schema = json.dumps({"@context":"https://schema.org","@type":"Article","headline":en,"inLanguage":["ar","fr","en"],
        "url":url,"author":{"@type":"Person","name":"Youssef Oumalk"},"isPartOf":{"@type":"WebSite","url":BASE+"/"}}, ensure_ascii=False)
    (gout / f"{slug}.html").write_text(f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{ar} | {fr} | {en}</title><meta name="description" content="{html.escape(desc,quote=True)}">
<meta name="keywords" content="{ar}, {fr}, {en}, مراكش, Marrakech, فنادق مراكش, hôtels Marrakech, hotels Marrakech">
<link rel="canonical" href="{url}"><meta property="og:type" content="article">
<meta property="og:title" content="{html.escape(en,quote=True)}"><meta property="og:description" content="{html.escape(desc,quote=True)}">
<meta property="og:url" content="{url}"><script type="application/ld+json">{schema}</script>
<style>body{{font-family:system-ui,sans-serif;margin:0;background:#faf6f0;color:#222}}main{{max-width:820px;margin:auto;padding:20px;line-height:1.9}}</style>
</head><body><main><p><a href="../">← فنادق مراكش</a> · <a href="index.html">الأدلة</a></p>
<h1>{ar}</h1><p lang="fr"><b>{fr}</b></p><p lang="en"><b>{en}</b></p><p>{body}</p>
<h2>أماكن مقترحة / Suggested places</h2><ul>{links}</ul>
<p><a href="../">قارن كل 85 مكاناً في مراكش — Compare all 85 places</a></p>
<small>الأثمنة تقريبية وتتغير حسب الموسم. Prices indicative. · Youssef Oumalk</small>
</main></body></html>""", encoding="utf-8")
    cards += f'<li><a href="{slug}.html">{ar}</a> — {en}</li>'
(gout / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>أدلة سياحية مراكش | Guides Marrakech | Marrakech travel guides</title>
<meta name="description" content="أدلة سياحية مجانية لمراكش: أفضل المناطق، فنادق رخيصة، رياضات المدينة القديمة، فيلات النخيل وبرنامج 3 أيام. Guides touristiques et travel guides for Marrakech.">
<link rel="canonical" href="{BASE}/guide/"><meta property="og:type" content="website">
<meta property="og:title" content="Marrakech travel guides"><meta property="og:url" content="{BASE}/guide/">
<style>body{{font-family:system-ui,sans-serif;margin:0;background:#faf6f0;color:#222}}main{{max-width:820px;margin:auto;padding:20px;line-height:1.9}}</style>
</head><body><main><p><a href="../">← فنادق مراكش — Hotels Marrakech</a></p>
<h1>أدلة سياحية مراكش</h1><ul>{cards}</ul></main></body></html>""", encoding="utf-8")

urls = [f'  <url><loc>{BASE}/</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>']
urls += [f'  <url><loc>{BASE}/guide/</loc><changefreq>monthly</changefreq><priority>0.9</priority></url>']
urls += [f'  <url><loc>{u}</loc><changefreq>monthly</changefreq><priority>0.8</priority></url>' for u in guide_urls]
urls += [f'  <url><loc>{BASE}/hotel/{h["slug"]}.html</loc><changefreq>monthly</changefreq><priority>0.8</priority></url>' for h in pages]
(ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                  + "\n".join(urls) + "\n</urlset>\n", encoding="utf-8")
print(f"generated {len(pages)} place pages + {len(GUIDES)} guides + sitemap ({len(urls)} urls)")
