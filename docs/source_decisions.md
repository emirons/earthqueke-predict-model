# Kaynak kararları (Faz 0)

Tarih: 2026-12-19. Otomatik denetim çıktısı: [sources.md](sources.md). Bu dosya denetimden çıkan kararları tutar.

Denetimin sınırı: "erişildi" yalnızca test isteğinin yanıt verdiğini gösterir. Aşağıdaki "veri uç noktası" sütunu, gerçek veri mi yoksa yalnızca tanıtım sayfası mı sınandığını ayırır. Tanıtım sayfası sınananlarda indirme yolu ilgili fazda netleşecek.

## Durum

| Kaynak | Sınanan | Karar |
|---|---|---|
| USGS event + akış | veri uç noktası (JSON) | Kullan |
| EMSC event + moment tensör | veri uç noktası (JSON) | Kullan |
| ISC event | veri uç noktası (metin) | Kullan |
| GCMT | veri dosyası (ndk) | Kullan |
| KOERI FDSN station | veri uç noktası | Kullan |
| KOERI katalog | HTML liste (son depremler) | Kullan; tarihsel arşiv yolu Faz 1'de |
| **AFAD event** | veri uç noktası (JSON) | **Açık madde — aşağıya bak** |
| **AFAD tdvms** | bağlantı kurulamadı | **Açık madde — aşağıya bak** |
| NGL istasyon, adım, final, rapid | veri dosyaları | Kullan. **IGS14 kaldırılmış, tek çerçeve IGS20** |
| SWPC GloTEC, Kp | veri uç noktası (JSON) | Kullan |
| GFZ Kp, OMNI | veri dosyaları | Kullan |
| Kyoto Dst | HTML tablo | Kullan; ayrıştırıcı gerekir |
| IGS GIM (CDDIS) | giriş sayfasına yönlendi | Kullan; **NASA Earthdata hesabı gerekli** |
| GEM faylar, PB2002 | veri dosyaları | Kullan (Faz 0'da indirildi) |
| Slab2 | ScienceBase JSON | Kullan |
| Copernicus DEM, Natural Earth | veri dosyaları | Kullan |
| EFSM20, MTA, GSRM, WSM, CRUST1.0, LITHO1.0, GLiM, Vs30, su tablası, heyelan | tanıtım sayfası | Kullan; indirme yolu Faz 2'de |
| Isı akısı (IHFC) | ihfc-iugg.org HTTP 500 veriyor; GFZ DOI sayfası açılıyor | GFZ DOI üzerinden al |
| GRACE, ERA5-Land | tanıtım sayfası | Kullan; **Earthdata ve Copernicus CDS hesabı gerekli** |

## Açık maddeler

### 1. AFAD olay servisi yalnızca yakın tarihi döndürüyor
- Gerçek adres: `https://servisnet.afad.gov.tr/apigateway/deprem/apiv2/event/filter` (eski `deprem.afad.gov.tr/apiv2/...` buraya yönleniyor).
- Gözlem: 10–12 Aralık 2026 için 227 olay döndü. 1–3 Aralık 2026 ve daha eski her aralık (2023 Şubat dahil) boş liste döndü. Yani servis bu testlerde kabaca son 10 günü veriyor.
- Bilinmeyen: bunun kalıcı bir kısıt mı, geçici bir durum mu, yoksa farklı bir parametre mi gerektirdiği. Sınanmadı.
- Etki: AFAD canlı akış için kullanılabilir, ama 2000'den bugüne tarihsel Türkiye kataloğu bu uç noktadan alınamıyor.
- Faz 1'de sırayla denenecek: (a) AFAD olay kataloğu web arayüzünün dışa aktarımı, (b) KOERI tarihsel katalog, (c) EMSC + ISC'nin Türkiye kesiti.
- PLAN.md Bölüm 13 koşul 1 kapsamında: tarihsel dönemde Türkiye öncelik sırası (AFAD > KOERI > EMSC > USGS) değişebilir. Karar Faz 1 başında verilir ve `changelog.md` içine yazılır.

### 2. AFAD tdvms (dalga formu) bağlantı vermiyor
- Gözlem: sunucu yanıt göndermeden bağlantıyı kapattı (iki farklı istemci kimliğiyle).
- Etki: yalnızca Faz 6 (gürültü özeti). KOERI ağı (KO) erişilebilir olduğu için Faz 6 bloke değil; TU/TK ağları eklenemezse istasyon kapsaması azalır.

### 3. Kullanıcı tarafında açılacak hesaplar
- NASA Earthdata (CDDIS IONEX, GRACE) — Faz 5'ten önce
- Copernicus CDS (ERA5-Land) — Faz 5'ten önce

## Izgara (dondurulmuş)

Ayrıntı: [grid_manifest.json](grid_manifest.json).

- Türkiye: H3 çözünürlük 5, 6.700 hücre, ortalama 273 km².
- Dünya: H3 çözünürlük 3, 41.162 hücrenin 13.279'u aktif.
- Aktif kuralında "faya 100 km'den yakın" ölçütü **hücre merkezinden** ölçülür (fay ve levha sınırı çizgileri 10 km aralıkla sıklaştırılmış noktalara).
- Kural kataloğu: USGS, 1976-01-01 → 2026-12-01, M ≥ 5,0, 85.346 olay; tamamı aktif hücrelerin içinde.
- Plandaki tahminler (~7.000 ve ~10.000) ile fark: Dünya aktif hücre sayısı %33 fazla çıktı. Tahmini satır sayısı ~98 milyondan ~131 milyona çıkar; tek makinede işlenebilirlik değişmez.
