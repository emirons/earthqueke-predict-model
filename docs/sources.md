# Kaynak denetimi

Denetim zamanı: 2026-12-19 18:31 UTC · Üreten: `uv run python -m eqds.audit.sources`

Bu dosya otomatik üretilir. Elle yazılan kararlar `docs/source_decisions.md` içindedir.

| Kaynak | Grup | Kullanım | Sonuç | HTTP | Süre (sn) | Gecikme (sa) | Hesap |
|---|---|---|---|---|---|---|---|
| `usgs_event` | catalog | Dünya ana kataloğu | erişildi | 200 | 0.73 | 0.5 | none |
| `usgs_feed` | catalog | Dünya canlı akış | erişildi | 200 | 0.42 | 0.1 | none |
| `emsc_event` | catalog | Avrupa-Akdeniz kataloğu, canlı | erişildi | 200 | 0.92 | 0.1 | none |
| `emsc_mt` | catalog | Moment tensör | erişildi | 200 | 0.73 | 6 | none |
| `afad_event` | catalog | Türkiye ana kataloğu | erişildi | 200 | 0.39 | 0.25 | none |
| `koeri_catalog` | catalog | Türkiye ikinci katalog | erişildi | 200 | 0.31 | 0.25 | none |
| `isc_event` | catalog | Gözden geçirilmiş tarihsel katalog | erişildi | 200 | 0.98 | 17520 | none |
| `gcmt` | catalog | Odak mekanizması | erişildi | 206 | 13.75 | 2160 | none |
| `koeri_fdsn_station` | waveform | KO ağı istasyon meta verisi | erişildi | 200 | 1.37 | 0 | none |
| `afad_tdvms` | waveform | TU/TK ağı dalga formu | başarısız | - | 0.4 | 0 | none |
| `ngl_stations` | gnss | İstasyon listesi | erişildi | 206 | 0.72 | 24 | none |
| `ngl_tenv3_rapid` | gnss | Günlük konum serisi, rapid (IGS20) — canlı | erişildi | 206 | 1.38 | 24 | none |
| `ngl_tenv3_igs20` | gnss | Günlük konum serisi, final (IGS20) — tarihsel | erişildi | 206 | 1.38 | 336 | none |
| `ngl_steps` | gnss | Adım (step) dosyası | erişildi | 200 | 1.44 | 24 | none |
| `igs_gim_cddis` | space | Tarihsel TEC (IONEX) | hesap gerekli | 200 | 2.75 | 24 | account |
| `swpc_glotec` | space | Canlı TEC | erişildi | 200 | 0.42 | 0.5 | none |
| `swpc_kp` | space | Canlı Kp | erişildi | 200 | 0.23 | 3 | none |
| `gfz_kp` | space | Tarihsel Kp, ap, F10.7 | erişildi | 200 | 0.65 | 24 | none |
| `kyoto_dst` | space | Dst indeksi | erişildi | 200 | 1.07 | 1 | none |
| `omni` | space | Güneş rüzgârı, F10.7 | erişildi | 200 | 1.52 | 720 | none |
| `gem_faults` | tectonic | Dünya aktif fayları | erişildi | 206 | 0.3 | statik | none |
| `pb2002` | tectonic | Levha sınırları | erişildi | 206 | 0.48 | statik | none |
| `efsm20` | tectonic | Avrupa-Akdeniz fay kaynak modeli | erişildi | 200 | 0.83 | statik | none |
| `mta_faults` | tectonic | Türkiye diri fay haritası | erişildi | 200 | 0.8 | statik | none |
| `slab2` | tectonic | Dalma-batma levha geometrisi | erişildi | 200 | 0.91 | statik | none |
| `gsrm` | tectonic | Küresel gerinim hızı | erişildi | 200 | 1.2 | statik | none |
| `wsm` | tectonic | Gerilme yönü ve rejimi | erişildi | 200 | 0.56 | statik | none |
| `crust1` | crust | Kabuk yapısı | erişildi | 200 | 1.29 | statik | none |
| `litho1` | crust | Litosfer modeli | erişildi | 200 | 0.96 | statik | none |
| `glim` | crust | Yüzey litolojisi | erişildi | 200 | 0.45 | statik | none |
| `heat_flow` | crust | Isı akısı | erişildi | 200 | 1.77 | statik | none |
| `grace_mascon` | hydro | Aylık su kütlesi anomalisi (doğrulama) | erişildi | 200 | 2.05 | 1440 | account |
| `era5_land` | hydro | Yağış, toprak nemi, kar, basınç | erişildi | 200 | 1.12 | 120 | account |
| `usgs_vs30` | site | Vs30 | erişildi | 200 | 0.46 | statik | none |
| `copernicus_dem` | site | Yükseklik, eğim | erişildi | 206 | 0.57 | statik | none |
| `water_table` | site | Yeraltı su tablası derinliği (Fan vd. 2013) | erişildi | 200 | 0.32 | statik | none |
| `nasa_landslide` | site | Heyelan duyarlılığı | erişildi | 200 | 1.25 | statik | none |
| `natural_earth_coast` | site | Kıyı çizgisi | erişildi | 206 | 0.41 | statik | none |

## Sorunlu kaynaklar

- `afad_tdvms`: RemoteProtocolError: Server disconnected without sending a response.
