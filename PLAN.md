# Deprem Tahmin Modeli — Faz 1: Dataset Oluşturma ve Optimizasyon Planı

Sürüm: 1.0 (2026-12-19) · Durum: KİLİTLİ (2026-12-19, kullanıcı onayı) — değişiklik yalnızca Bölüm 13 koşullarıyla · Kapsam: yalnızca dataset (model Faz 2)

---

## 1. Amaç ve bilimsel çerçeve

**Amaç:** Dünya ve Türkiye için, canlı veriyle beslenebilen, tekrar üretilebilir, sızıntısız (leak-free) bir deprem tahmin dataseti üretmek.

**Tahmin tanımı (kilit karar):** "Şu gün, şu noktada, şu büyüklükte deprem olacak" türü deterministik tahmin bugünkü bilimle gösterilebilmiş değil. Bu yüzden dataset **olasılıksal forecast** için kurulur:

> Her hücre × her gün için: önümüzdeki 1 / 7 / 30 günde M ≥ eşik deprem olma olasılığı ve beklenen maksimum büyüklük.

Bunun dataset tasarımına üç doğrudan sonucu var:

1. **Baz çizgi zorunlu.** ETAS (artçı kümelenme modeli) oranı hem özellik hem kıyas olarak datasete girer. Faz 2'de model ETAS'ı geçemiyorsa bir şey öğrenmemiş demektir.
2. **Sınıf dengesizliği aşırı.** Pozitif satır oranı %0,1'in altında olacak. Negatif örnekleme ve ağırlıklandırma kuralları datasetle birlikte tanımlanır (Bölüm 9).
3. **Tartışmalı öncüller kontrol değişkeniyle birlikte gelir.** TEC anomalisi tek başına işe yaramaz; Kp/Dst/F10.7 ile birlikte saklanır ki güneş kaynaklı bozulmalar deprem sinyali sanılmasın.

---

## 2. Kilitlenen kararlar

Faz 0 sonunda imzalanır, sonra yalnızca Bölüm 13'teki koşullarla değişir.

| # | Karar | Değer |
|---|---|---|
| K1 | Mekansal ızgara | H3 altıgen. Türkiye: çözünürlük 5 (~253 km², kenar ~10 km). Dünya: çözünürlük 3 (~12.400 km²) |
| K2 | Türkiye sınır kutusu | 34–43°K, 25–46°D (komşu fay sistemleri dahil) |
| K3 | Dünya kapsamı | Yalnızca sismik olarak aktif hücreler (Bölüm 4.2 kuralı) |
| K4 | Zaman adımı | Günlük, UTC. Canlıda o günün satırı saatlik yenilenir |
| K5 | Zaman aralığı | 2000-01-01 → bugün |
| K6 | Büyüklük ölçeği | Hepsi Mw'ye dönüştürülür, orijinal değer ve tip saklanır |
| K7 | Etiket eşikleri | Türkiye: M ≥ 3,0 / 4,0 / 5,0. Dünya: M ≥ 5,0 / 6,0 / 7,0 |
| K8 | Etiket ufukları | 1, 7, 30 gün |
| K9 | Depolama | Parquet (zstd) + DuckDB, üç katman (ham / temiz / özellik) |
| K10 | Point-in-time kuralı | Her özellik yalnızca o gün gerçekten erişilebilir olan veriden hesaplanır (Bölüm 8) |
| K11 | Dalga formu | Ham dalga formu arşivlenmez. Yalnızca Türkiye istasyonlarından günlük gürültü özeti türetilir |
| K12 | Dil ve araçlar | Python 3.12, uv, ObsPy, Polars, GeoPandas, xarray, h3, pandera, pytest |

Çözünürlük gerekçesi: Türkiye'de katalog konum belirsizliği 5–10 km, daha ince ızgara gürültü üretir. Tahmini satır sayısı: Türkiye ~7.000 hücre × ~9.850 gün ≈ 69 milyon; Dünya ~10.000 aktif hücre × ~9.850 gün ≈ 98 milyon. İkisi de tek makinede DuckDB ile işlenebilir.

---

## 3. Mimari

```
kaynaklar ──► raw/ (ham, değiştirilmez, indirme zamanı damgalı)
                │
                ▼
            silver/ (temizlenmiş, birleştirilmiş, tek şema)
                │   events, gnss_station_daily, tec_grid, space_weather, ...
                ▼
            gold/  (hücre tabloları)
                    cell_static · cell_dynamic · env_aux · labels
                │
                ▼
            training_view (DuckDB görünümü; Faz 2 girişi)
```

Depo yapısı:

```
config/        grid.yaml, sources.yaml, features.yaml, thresholds.yaml
src/eqds/
  ingest/      kaynak başına bir modül (usgs.py, emsc.py, afad.py, ngl.py, ...)
  clean/       katalog birleştirme, büyüklük dönüşümü, GNSS temizleme
  grid/        H3 üretimi, komşuluk, raster→hücre örnekleme
  features/    static.py, seismicity.py, gnss.py, tec.py, hydro.py, noise.py
  labels/      etiket üretimi
  quality/     pandera şemaları, kalite raporları
  live/        canlı akış ve artımlı güncelleme
tests/
data/          raw/ silver/ gold/  (git dışı)
docs/          veri sözlüğü, kaynak lisansları, kalite raporları
```

Tek ilke: **geçmiş dataset ve canlı satır aynı özellik kodundan çıkar.** Ayrı iki kod yolu yazılmaz; eğitim/servis kayması böyle önlenir.

---

## 4. Mekansal-zamansal iskelet

### 4.1 Hücre kimliği
`cell_id` = H3 indeksi (string). Her hücre için merkez enlem/boylam, alan, 1. ve 2. halka komşu listesi saklanır.

### 4.2 Aktif hücre kuralı (Dünya)
Bir hücre şu koşullardan birini sağlarsa datasete girer:
- 1976'dan beri içinde veya 1. halka komşusunda en az bir M ≥ 5,0 deprem var, veya
- bilinen aktif faya ya da levha sınırına 100 km'den yakın.

Kural Faz 0'da bir kez çalıştırılır, hücre listesi dondurulur.

### 4.3 Zaman
Satır anahtarı `(cell_id, date)`. `date` günün 00:00 UTC anını temsil eder; o satırdaki tüm özellikler **o andan önce** erişilebilir veriden hesaplanır, etiketler **o andan sonrasına** bakar.

---

## 5. Şema

Senin üç tablo tercihin korunuyor; iki destek tablosu eklendi (`events`, `labels`).

### 5.1 `events` (temiz katman — birleşik deprem kataloğu)
`event_id, origin_time, lat, lon, depth_km, mag_mw, mag_orig, mag_type, mag_source, lat_err, lon_err, depth_err, n_stations, azimuthal_gap, rms, source_catalog, source_ids[], first_seen_at, last_updated_at, strike/dip/rake (varsa), cell_id_tr, cell_id_world, cluster_id, is_mainshock, nn_distance`

### 5.2 `cell_static` — statik hücre tablosu
Anahtar: `cell_id`. Bir kez üretilir. İçerik: Bölüm 7.1–7.3.

### 5.3 `cell_dynamic` — dinamik tektonik tablo
Anahtar: `(cell_id, date)`. İçerik: sismisite ve GNSS özellikleri (Bölüm 7.4–7.5).

### 5.4 `env_aux` — yardımcı ortam tablosu
Üç alt tablo, farklı tanecik:
- `env_global_daily` — anahtar `date`: Kp, Dst, F10.7, güneş rüzgârı
- `env_cell_daily` — anahtar `(cell_id, date)`: TEC, hidrolojik yük, gelgit gerilmesi
- `env_station_daily` — anahtar `(station_id, date)`: gürültü seviyesi, veri kesintisi

### 5.5 `labels`
Anahtar: `(cell_id, date)`. İçerik: Bölüm 9.

Her özellik sütunu için veri sözlüğünde: ad, birim, kaynak, hesap penceresi, gecikme (latency), eksik değer politikası.

---

## 6. Veri kaynakları

Senin bulduğun altı kaynak ✔ ile işaretli. Erişim notları bu oturumdaki araştırmaya dayanıyor; uç noktaların canlı testi Faz 0 işidir.

### 6.1 Deprem kataloğu ve odak mekanizması
| Kaynak | Kullanım | Erişim | Not |
|---|---|---|---|
| ✔ USGS ComCat | Dünya ana kataloğu, canlı | FDSN event servisi + GeoJSON akışları | Sorgu başına 20.000 olay sınırı, parçalı indirme |
| ✔ EMSC SeismicPortal | Avrupa-Akdeniz, canlı tetik, moment tensör | FDSN event, WebSocket (`standing_order`), `mtws` | Gecikme < 5 dk, lisans CC-BY 4.0 |
| AFAD | Türkiye ana kataloğu | deprem.afad.gov.tr olay servisi | Uç nokta parametreleri Faz 0'da doğrulanacak |
| KOERI | Türkiye ikinci katalog, çapraz kontrol | KOERI katalog sayfası | |
| ISC Bulletin / ISC-GEM | Gözden geçirilmiş tarihsel katalog | ISC FDSN event | ~2 yıl gecikmeli; yalnızca geçmiş için |
| GCMT | Odak mekanizması (M ≥ ~5) | globalcmt.org katalog dosyaları | |

### 6.2 Dalga formu (yalnızca gürültü özeti için)
| Kaynak | Erişim |
|---|---|
| ✔ KOERI (ağ kodu KO) | `eida.koeri.boun.edu.tr/fdsnws/` — dataselect, station, WFCatalog, availability |
| AFAD (ağ kodları TU, TK) | `tdvms.afad.gov.tr` |

### 6.3 Jeodezi
| Kaynak | Kullanım | Not |
|---|---|---|
| ✔ Nevada Geodetic Lab (NGL) | İstasyon günlük konum serileri (tenv3), adım (steps) dosyası, MIDAS hızları | Üç ürün: final (haftalar gecikmeli), rapid 24 sa (24 sa gecikme), ultra-rapid 5 dk (~2 sa gecikme). Referans çerçeve IGS14 → IGS20 geçişi var; tek çerçeveye sabitlenecek |

### 6.4 İyonosfer ve uzay havası
| Kaynak | Kullanım | Not |
|---|---|---|
| IGS GIM (IONEX, NASA CDDIS) | **Tarihsel TEC** 2000+ | NASA Earthdata hesabı gerekir |
| ✔ NOAA SWPC GloTEC | **Canlı TEC** | Arşiv yalnızca 2025'ten itibaren (NCEI). Tarihsel eğitim için tek başına yetmez |
| GFZ Potsdam Kp | Tarihsel Kp (1932+) | |
| ✔ NOAA SWPC Kp | Canlı Kp | JSON servisi |
| Kyoto WDC Dst | Fırtına indeksi | |
| NASA OMNIWeb | F10.7, güneş rüzgârı | |

**Kritik bulgu:** GloTEC geçmişi 2025'te başlıyor. Çözüm: eğitim IGS GIM ile yapılır; 2025+ örtüşme döneminde GloTEC ↔ IGS GIM arası hücre bazlı kalibrasyon çıkarılır; canlıda GloTEC bu kalibrasyondan geçirilir.

### 6.5 Tektonik ve fay geometrisi
| Kaynak | İçerik |
|---|---|
| GEM Global Active Faults | Dünya aktif fay izleri, kayma tipi, kayma hızı |
| EFSM20 | Avrupa-Akdeniz fay kaynak modeli |
| MTA Diri Fay Haritası | Türkiye ayrıntılı fay (lisans ve erişim Faz 0'da netleşecek) |
| Slab2 (USGS) | Dalma-batma levhası derinlik, eğim |
| PB2002 (Bird 2003) | Levha sınırları ve tipleri |
| GSRM v2.1 | Küresel gerinim hızı |
| World Stress Map | Gerilme yönü ve rejimi |

### 6.6 Kabuk, kayaç, litoloji
| Kaynak | İçerik |
|---|---|
| CRUST1.0 / LITHO1.0 | Kabuk kalınlığı, Moho derinliği, katman hızları (Vp, Vs), yoğunluk |
| GLiM | Yüzey litoloji sınıfı |
| IHFC Küresel Isı Akısı | Isı akısı |

### 6.7 Hidroloji ve yüzey yükü
| Kaynak | İçerik | Not |
|---|---|---|
| GRACE / GRACE-FO mascon | Aylık toplam su kütlesi anomalisi | 2002+, 2017–18 boşluk, ~2 ay gecikme → canlıda kullanılamaz, yalnızca doğrulama |
| ERA5-Land (Copernicus CDS) | Yağış, toprak nemi, kar su eşdeğeri, yüzey basıncı | ~5 gün gecikme; CDS hesabı gerekir. Canlı ve tarihsel ana kaynak |
| Katı yer gelgiti | Gelgit gerilmesi | Veri indirmeden hesaplanır |

### 6.8 Zemin, topoğrafya, ikincil afet
| Kaynak | İçerik |
|---|---|
| USGS Global Vs30 | Zemin sınıfı vekili |
| Copernicus GLO-30 DEM | Yükseklik, eğim, pürüzlülük |
| Fan vd. 2013 | Yeraltı su tablası derinliği |
| Zhu vd. 2017 formülü | Sıvılaşma duyarlılığı (Vs30, su tablası, yağış, suya uzaklıktan hesaplanır) |
| NASA Heyelan Duyarlılık Haritası | Heyelan duyarlılığı |
| Natural Earth / GSHHG | Kıyıya uzaklık (tsunami vekili) |

---

## 7. Değişken kataloğu

Senin başlıkların → somut sütunlar.

### 7.1 Kayaç yapısı · Kabuk yapısı ve litoloji → `cell_static`
`litho_class`, `litho_class_frac_*`, `crust_thickness_km`, `moho_depth_km`, `upper_crust_vp/vs`, `crust_density`, `sediment_thickness_km`, `heat_flow_mw_m2`

### 7.2 Tektonik ve fay geometrisi → `cell_static`
`dist_nearest_fault_km`, `fault_length_in_cell_km`, `fault_count`, `dominant_slip_type`, `max_slip_rate_mm_yr`, `fault_strike_mean`, `fault_dip_mean`, `dist_plate_boundary_km`, `plate_boundary_type`, `slab_depth_km`, `slab_dip`, `strain_rate_2nd_inv`, `stress_regime`, `shmax_azimuth`, `gnss_secular_velocity_e/n`

### 7.3 Yerdeki etkiyi değiştiren değişkenler → `cell_static`
`vs30_mean`, `vs30_p10`, `site_class` · `elev_mean`, `slope_mean`, `slope_p90`, `roughness` · `water_table_depth_m`, `liquefaction_suscept` · `landslide_suscept`, `dist_coast_km`

Bunlar depremin oluşma olasılığını değil etkisini değiştirir. Aynı tabloda dururlar ama veri sözlüğünde `role = impact` olarak işaretlenirler; Faz 2'de oluşum modeline girdi olarak verilmezler.

### 7.4 Sismisite → `cell_dynamic`
Pencereler: 1, 7, 30, 90, 365 gün. Kapsam: hücre, 1. halka, 2. halka.
- Sayım ve oran: `n_m{eşik}_{pencere}`, `rate_zscore_{pencere}`
- Enerji: `energy_sum_{pencere}`, `benioff_strain_{pencere}`
- Büyüklük: `max_mag_{pencere}`, `b_value_{pencere}`, `b_value_err`, `a_value`, `mc_{pencere}` (b-değeri en az 50 olay yoksa boş)
- Zaman: `days_since_m{eşik}`, `interevent_mean`, `interevent_cv`
- Derinlik: `depth_mean`, `depth_std`
- Kümelenme: `n_foreshock_candidates`, `nn_distance_min`, `in_aftershock_sequence`
- Baz çizgi: `etas_rate`, `etas_prob_m{eşik}_{ufuk}`
- Mekanizma: `dominant_mechanism_365d`

### 7.5 Yer kabuğu kayması → `cell_dynamic`
`gnss_n_stations_r50km`, `gnss_nearest_station_km`, `gnss_resid_e/n/u_{7,30,90}d` (trend, mevsimsellik ve adımlar çıkarıldıktan sonra), `gnss_rate_anomaly_{30,90}d`, `gnss_strain_rate_anomaly` (yalnızca Türkiye, yeterli istasyon varsa), `gnss_data_age_days`

### 7.6 Yanlış-pozitif önleme → `env_aux`
- **Uzay havası** (`env_global_daily`): `kp_max`, `kp_mean`, `ap`, `dst_min`, `f107`, `sw_speed`, `geomag_disturbed` (Kp ≥ 4 veya Dst ≤ −50)
- **İyonosfer** (`env_cell_daily`): `tec_mean`, `tec_anom_z_15d`, `tec_anom_z_27d`, `tec_source` (igs_final / igs_rapid / glotec)
- **Mevsimsel yüzey yükü** (`env_cell_daily`): `precip_{7,30,90}d`, `soil_moisture_anom`, `snow_we_anom`, `surface_pressure_anom`, `hydro_load_proxy`, `day_of_year_sin/cos`
- **Gelgit** (`env_cell_daily`): `tidal_shear_stress`, `tidal_normal_stress`, `tidal_phase`
- **Sensör ve ortam gürültüsü** (`env_station_daily` + hücreye özet): `noise_psd_{0.1-1,1-10,10-20}hz_db`, `noise_anom_z`, `gap_fraction`, `n_active_stations_r100km`, `nearest_station_km`, `detection_mc_est`
- **İkincil afet riski**: `landslide_suscept`, `liquefaction_suscept`, `dist_coast_km` (statik, 7.3 ile ortak)

`detection_mc_est` en önemli yanlış-pozitif kalkanıdır: ağ sıklaştığında küçük deprem sayısı artar, bu gerçek sismisite artışı gibi görünür. Bu sütun o yanılgıyı ayırmaya yarar.

---

## 8. Point-in-time doğruluğu (sızıntı önleme)

En sık yapılan ve en pahalı hata buradadır; kurallar baştan sabit.

1. **Her ham kayıt iki zaman taşır:** olay zamanı ve `available_at` (o verinin kullanıcıya ulaştığı an).
2. **Özellik hesabı yalnızca `available_at < date` kayıtları görür.**
3. **Kaynak gecikmeleri tabloya yazılır** (`config/sources.yaml`): GNSS rapid 24 sa, ERA5-Land 5 gün, IGS rapid GIM ~1 gün, ISC ~2 yıl vb. Geçmiş için özellik üretirken bile canlıda kullanılacak ürünün gecikmesi uygulanır.
4. **Katalog revizyonu:** canlıda ilk yayınlanan büyüklük sonradan değişir. Tarihsel eğitimde gözden geçirilmiş katalog kullanılır, ama canlı toplama başladığı andan itibaren ilk-yayın değerleri de saklanır; ikisi arasındaki fark ölçülüp raporlanır.
5. **Zamansal bölme:** eğitim / doğrulama / test ayrımı yalnızca zamana göre yapılır, rastgele değil. Bölme sınırlarında 30 günlük tampon bırakılır. Bölme tarihleri datasetle birlikte dondurulur.
6. **Mekansal sızıntı testi:** komşu hücre özellikleri etiket penceresine taşmıyor mu — otomatik test.

---

## 9. Etiketler ve örnekleme

`labels` tablosu, her `(cell_id, date)` için:
- `y_m{eşik}_{ufuk}d` — ikili: ufuk içinde hücrede M ≥ eşik var mı
- `y_ring1_m{eşik}_{ufuk}d` — aynısı, hücre + 1. halka için (konum belirsizliğine tolerans)
- `max_mag_{ufuk}d`, `n_events_m{eşik}_{ufuk}d`
- `y_mainshock_only_*` — artçılar ayıklanmış sürüm (Zaliapin en yakın komşu yöntemiyle kümeleme)
- `label_complete` — ufuk henüz dolmadıysa yanlış

Örnekleme: tam tablo saklanır; yanında `sample_weight` ve eğitim için hazır bir alt küme tanımı (tüm pozitifler + zaman ve bölgeye göre katmanlı negatif örnek) verilir. Negatifler atılmaz, yalnızca seçilir.

---

## 10. Veri kalitesi ve optimizasyon

**Katalog temizliği**
- Çoklu katalog birleştirme: zaman ±16 sn, mesafe ±50 km, büyüklük ±0,5 içinde eşleşen kayıtlar tek olay. Öncelik sırası: Türkiye için AFAD > KOERI > EMSC > USGS; Dünya için ISC > USGS > EMSC.
- Büyüklük dönüşümü: Türkiye için Kadirioğlu & Kartal (2016), Dünya için Scordilis (2006) bağıntıları.
- Patlatma / taş ocağı ayıklama: olay tipi etiketi + gündüz saati ve sığ derinlik kümelenme kontrolü.
- Tamamlılık büyüklüğü (Mc): hücre grubu × yıl bazında maksimum eğrilik yöntemi. Mc altı olaylar özelliklerden dışlanır.

**GNSS temizliği**
- Adım düzeltme (anten değişimi, deprem atımı), aykırı değer atma, doğrusal trend ve yıllık/yarı yıllık bileşen çıkarma, ortak-mod gürültü filtresi (bölgesel).

**Raster → hücre**
- Alan ağırlıklı ortalama; kategorik veride baskın sınıf + sınıf oranları.

**Eksik veri**
- Doldurma yok, açık işaret var: her özellik grubu için `*_available` bayrağı. Doldurma kararı Faz 2'ye bırakılır.

**Şema ve test**
- Her tabloda pandera şeması: tip, aralık, boşluk oranı, anahtar tekilliği.
- Birim testler: bilinen depremler üzerinde elle doğrulanmış özellik değerleri (ör. 6 Şubat 2023 Kahramanmaraş öncesi ve sonrası satırlar).
- Kalite raporu: özellik başına eksik oranı, dağılım, zamansal kayma, özellikler arası korelasyon.

**Depolama optimizasyonu**
- Parquet zstd, `year` ve `region` bölümlemesi, `cell_id` sıralı; float32; kategorikler sözlük kodlu.
- Artımlı hesap: günlük güncellemede yalnızca etkilenen hücre-gün satırları yeniden hesaplanır.

**Sürümleme**
- Her dataset sürümü: kod commit'i + config özeti + kaynak indirme tarihleri içeren manifest dosyası.

---

## 11. Fazlar ve kabul kriterleri

Sıra bağımlılığa göredir. Her faz kabul kriteri sağlanmadan kapanmaz.

**Faz 0 — Temel ve kaynak denetimi**
- Depo iskeleti, git, uv ortamı, config dosyaları
- Bölüm 6'daki her kaynağa gerçek bir test isteği; erişim, lisans, hız sınırı, gecikme `docs/sources.md` içinde belgelenir
- Hesaplar: NASA Earthdata, Copernicus CDS
- H3 ızgara üretimi, aktif hücre listesi dondurulur
- ✅ Kabul: tüm kaynaklar "erişildi / alternatifle değiştirildi / kapsam dışı" olarak işaretli; şema ve bu plan imzalı

**Faz 1 — Deprem kataloğu**
- USGS, EMSC, AFAD, KOERI, ISC, GCMT indirme
- Birleştirme, Mw dönüşümü, kümeleme, Mc haritası
- ✅ Kabul: bilinen 20 büyük deprem katalogda tek kayıt olarak doğru; yinelenen oranı < %0,5; Mc raporu hazır

**Faz 2 — Statik hücre tablosu**
- Fay, levha, kabuk, litoloji, Vs30, DEM, su tablası, sıvılaşma, heyelan katmanları
- ✅ Kabul: `cell_static` tüm hücreler için dolu, harita üzerinde göz kontrolü yapılmış

**Faz 3 — Sismisite özellikleri ve etiketler**
- Pencere özellikleri, b-değeri, ETAS uyumu, etiket üretimi
- ✅ Kabul: sızıntı testleri geçiyor; ETAS baz çizgisi geriye dönük testte makul (literatürle uyumlu) skor veriyor

**Faz 4 — GNSS**
- NGL indirme, temizleme, hücre özellikleri
- ✅ Kabul: bilinen büyük depremlerin atımı serilerde doğru yerde; deprem öncesi satırlarda atım sızıntısı yok

**Faz 5 — Yardımcı ortam tablosu**
- Uzay havası, TEC (IGS GIM + GloTEC kalibrasyonu), ERA5-Land, gelgit
- ✅ Kabul: TEC anomalisi bilinen jeomanyetik fırtınalarda tetikleniyor ve `geomag_disturbed` bayrağıyla örtüşüyor

**Faz 6 — Gürültü ve tespit kapasitesi**
- KOERI/AFAD istasyon meta verisi, günlük gürültü özeti, `detection_mc_est`
- ✅ Kabul: tahmini Mc ile katalogdan ölçülen Mc tutarlı

**Faz 7 — Birleştirme, kalite, dondurma**
- `training_view`, kalite raporu, veri sözlüğü, zamansal bölme, sürüm v1.0
- Yapay zeka modeli için dışa aktarım: `(hücre × zaman penceresi × özellik)` tensörü, H3 komşuluk matrisi, yalnızca eğitim döneminden hesaplanmış normalizasyon istatistikleri
- ✅ Kabul: tüm şema testleri yeşil; dataset sıfırdan tek komutla yeniden üretilebiliyor

**Faz 8 — Canlı akış**
- EMSC WebSocket + USGS akışı, NGL rapid, GloTEC, SWPC Kp, artımlı güncelleme
- ✅ Kabul: 14 gün kesintisiz çalışma; canlı üretilen satırlar aynı günler için sonradan toplu üretilenlerle tolerans içinde eşleşiyor

Faz 2, 4, 5, 6 birbirinden bağımsızdır ve Faz 1'den sonra paralel yürüyebilir.

---

## 12. Riskler

| Risk | Etki | Önlem |
|---|---|---|
| GloTEC geçmişi kısa | TEC özelliğinde eğitim/canlı uyumsuzluğu | IGS GIM ile eğit, örtüşme döneminde kalibre et |
| AFAD servisinde belgelenmemiş değişiklik | Türkiye kataloğu kesilir | KOERI + EMSC yedek; ham yanıtlar saklanır |
| MTA fay verisi lisans/erişim | Türkiye fay ayrıntısı düşer | GEM + EFSM20 yeterli taban sağlar |
| Ağ yoğunluğu zamanla değişti | Sahte sismisite artışı | Mc tabanlı filtre + `detection_mc_est` |
| NGL referans çerçeve geçişi | Serilerde yapay sıçrama | Tek çerçeveye sabitle, geçiş tarihini adım olarak işaretle |
| Katalog revizyonu | Canlı ile eğitim arasında fark | İlk-yayın değerlerini sakla, farkı ölç |
| Aşırı sınıf dengesizliği | Model öğrenemez | Halka etiketleri, daha düşük eşikler, ağırlıklar |
| Disk ve indirme hacmi | Gecikme | Ham dalga formu yok; ERA5 yalnızca gerekli değişken ve alan; tahmini toplam 50–150 GB |

---

## 13. Değişiklik politikası

Faz 0 kabulünden sonra plan, şema ve kilit kararlar yalnızca şu durumlarda değişir:
1. Bir kaynak erişilemez hale gelir veya lisansı kullanımı engeller
2. Sızıntı ya da veri hatası tespit edilir
3. Bir özellik teknik olarak üretilemez çıkar

Bunların dışındaki her fikir `docs/backlog.md` dosyasına yazılır ve v2'ye kalır. Her değişiklik gerekçesiyle `docs/changelog.md` içine kaydedilir.

---

## 14. Faz 2'ye (model) teslim edilecekler

- `gold/` tabloları + `training_view`
- Veri sözlüğü (her sütun: tanım, birim, kaynak, gecikme, rol)
- Dondurulmuş zamansal bölme tarihleri
- ETAS baz çizgi skorları
- Kalite raporu ve bilinen sınırlamalar
- Canlı akış servisi (aynı özellik kodu)

---

## 15. Bilinçli olarak kapsam dışı (v2 adayları)

Coulomb gerilme değişimi, InSAR deformasyonu, radon / yeraltı suyu kimyası, termal uydu anomalileri, ham dalga formu üzerinde derin öğrenme, baraj doluluk verisi, nüfus ve yapı stoku (risk/kayıp tarafı).
