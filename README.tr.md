[English](README.md) · **Türkçe**

# Premiere Pro, yapay zekâ medyasında dışa aktarırken donuyor ("Validating ingredients 100%") — C2PA / Content Credentials

**Belirti:** Adobe Premiere Pro ya da Media Encoder'da dışa aktarma
**"Validating ingredients (N of N) 100%"** (içerik bileşenleri doğrulanıyor)
ekranında (ya da "Checking for Content Credentials" (İçerik Kimlik Bilgileri denetleniyor) ekranında)
takılı kalır. Kodlama hiç başlamaz. Hiçbir çıktı dosyası yazılmaz. İptal düğmesi yine de çalışır.

**Neden (Premiere'in kendi trace log'u (iz günlüğü) ile kanıtlandı):** Zaman çizelgende
**C2PA manifest**'i ("Content Credentials", yani İçerik Kimlik Bilgileri) taşıyan
medya var. Bunlar genelde yapay zekâ ile üretilmiş kliplerdir: **Google Flow / Veo** (MP4)
ya da **ElevenLabs** (MP3). Premiere bu durumda dışa aktarılan dosyayı imzalamaya çalışır.
İmzalayıcı da `ContentAuthenticity: Begin - GetPlaceholderManifest` satırında takılır.
Bu, **daha tek bir kare bile kodlanmadan** olur.

**Geçici çözüm (kayıpsız, hiçbir şeyi bozmaz):** Etkilenen kaynakların C2PA manifest'i
olmayan stream copy (akış kopyalama) remux'larını yap. Ses ve görüntü paketleri bit bit
aynı kalır, bunu md5 ile doğruladık. Projenin bir *kopyasını* bu dosyalara relink et
(yeniden bağla). Sonra **"Apply Content Credentials preferences at export"**
(dışa aktarırken İçerik Kimlik Bilgileri tercihlerini uygula) **işaretsizken** dışa aktar.

> [!IMPORTANT]
> C2PA'yı çıkarmak, son dosyandaki makinenin okuyabildiği yapay zekâ kaynak bilgisini siler.
> Özgün dosyalarını sakla. Yayınladığın yerde yapay zekâ kullandığını belirt.
> Bunu kullanmadan önce [Şeffaflık / etik](#transparency--ethics) bölümünü oku.

Şunlarla çalışır: Claude Code (`SKILL.md`), OpenAI Codex / ChatGPT (`AGENTS.md`,
`prompts/system-prompt.md`), Gemini CLI (`GEMINI.md`), GitHub Copilot
(`.github/copilot-instructions.md`). İstersen bu README'yi elle de takip edebilirsin.

---

## İçindekiler

- [Belirti](#symptom)
- [Kök neden: günlükteki kanıt](#root-cause-the-log-evidence)
- [Adım 1 — Premiere'in gizli trace log'unu aç](#step-1--turn-on-premieres-hidden-trace-log)
- [Adım 2 — C2PA taşıyan kaynakları bul](#step-2--find-the-sources-that-carry-c2pa)
- [Test tablosu](#test-matrix)
- [Adım adım geçici çözüm](#workaround-step-by-step)
- [Elediğimiz yanlış inanışlar](#myths-we-ruled-out)
- [Windows notları (doğrulanmadı)](#windows-notes-unverified)
- [Üreticinin düzeltme durumu](#vendor-fix-status)
- [Şeffaflık / etik](#transparency--ethics)
- [Betikler](#scripts)
- [Katkıda bulunmak](#contributing) · [Lisans](#license)

---

<a id="symptom"></a>
## Belirti

- Premiere Pro'dan **ya da** Adobe Media Encoder'dan dışa aktarma
  **"Validating ingredients (2 of 2) 100%"** / "Checking for Content
  Credentials" gösterir ve orada kalır. Media Encoder gri görünür, ilerlemez.
- Hangi ön ayar olursa olsun (H.264, HEVC, ProRes), donanım ya da yazılım kodlaması,
  yalnız görüntü, hatta 1 saniyelik bir giriş/çıkış aralığı bile olsa aynı olur.
- Premiere'i yeniden başlatmak, Wi-Fi'ı kapatmak, Premiere ile Media Encoder arasında
  geçiş yapmak sorunu çözmez.
- Biz bunu **macOS'ta (Apple silicon) Premiere Pro 26.5.3 ve 27.0.1** sürümlerinde gördük.
- Yalnız yapay zekâ ile üretilmiş medya içeren projeler etkilenir.

<a id="root-cause-the-log-evidence"></a>
## Kök neden: günlükteki kanıt

İlerleme penceresi "100%" yazar. Bu yüzden muxer ya da son kareler takılmış gibi görünür.
Premiere'in trace log'u başka bir şey gösterir. Aşağıda donan bir dışa aktarmadan bir
alıntı var (iş parçacığı numaraları çıkarıldı, dosya yolları değiştirildi; sondaki
satırlar kısaltıldı):

```text
<ContentCredential>        <8>  PrepareContentCredentials: hasCRInfo=1 crInfoProcessed=1 ingredients=2 mProcessingItems=0
<ContentAuthenticityCache> <8>  GetCachedEntryForFile Success: …/voice/dialogue_01.mp3
<ContentCredential>        <8>  PrepareContentCredentials: validated ingredient 1 of 2
<ContentAuthenticityCache> <8>  GetCachedEntryForFile Success: …/clips/shot_010.mp4
<ContentCredential>        <8>  PrepareContentCredentials: validated ingredient 2 of 2      ← the "100%" on screen
<EncoderHost>              <6>  Mediacore Exporter with output sequence is created.
<ExporterMPEG4>            <6>  SavePrevious, w= 3840, h= 2160, fps = 24
<ContentCredential>        <10> PrepareContentCredentialsForInPlaceSigning: reached start of method
<ContentCredential>        <10> FinishReadingContentCredentials: reached end of method
<ContentAuthenticity>      <7>  Begin - GetPlaceholderManifest                              ← last line. No "End".
```

Sıra her zaman aynıdır:

1. `PrepareContentCredentials … ingredients=N` — Premiere, Content Credentials taşıyan N kaynak dosya buldu.
2. `validated ingredient k of N` — her biri doğrulanır (ilerleme çubuğu budur).
3. `Mediacore Exporter with output sequence is created` — kodlayıcı nesnesi oluştu…
4. `PrepareContentCredentialsForInPlaceSigning: reached start of method` — …ama önce çıktı imzalanmaya hazırlanmalı,
5. `ContentAuthenticity: Begin - GetPlaceholderManifest` — **hiç bitmez.** `End - GetPlaceholderManifest` yok, `Mediacore Exporter has been started` yok, `Exporter finished` yok.

Yani donma, **Content Credentials imzalama işleminin içinde (yer tutucu manifest
hazırlanırken), kodlama başlamadan önce** olur. Sorun MP4 muxer'ı değil, örnekleme
hızı değil, zaman damgaları değil.

Karşılaştırma için başarılı bir dışa aktarma:

```text
<ContentCredential> <8>  PrepareContentCredentials: hasCRInfo=0 crInfoProcessed=1 ingredients=0 mProcessingItems=0
<EncoderHost>       <6>  Mediacore Exporter with output sequence is created.
<ContentCredential> <10> PrepareContentCredentialsForInPlaceSigning: reached start of method
<EncoderHost>       <6>  Mediacore Exporter has been started.
<H26xCodec>         <1>  Time taken for; video =613 audio=0 mux=115
<ExporterHost::BeginThreadExport> <5> Exporter finished in : 1.25474 seconds. Result code: 0
```

`scripts/premiere_log_check.py` günlüğü okur ve her dışa aktarma denemesi için tam
olarak bu sonucu yazar (senin dosya yollarını yazmadan).

Başka sürümlerden gelenler de dahil, daha fazla günlük imzası
[`docs/log-signatures.md`](docs/log-signatures.md) dosyasında toplanıyor.

<a id="step-1--turn-on-premieres-hidden-trace-log"></a>
## Adım 1 — Premiere'in gizli trace log'unu aç

Premiere'de hiçbir menüde görünmeyen bir hata ayıklama konsolu var.

1. Premiere'de **Cmd+F12** tuşlarına bas (Windows: **Ctrl+F12**). **Console** (Konsol) paneli açılır.
2. Panel menüsünü aç (panel başlığının yanındaki ☰) → **Trace Volume View** (iz düzeyi görünümü).
3. Aşağıdaki kategorilerin her birini bul ve değerini **10** yap (sayı sürüklenebilir
   bir alandır: sürükle ya da tıklayıp yaz):
   - `ContentCredential`
   - `ContentAuthenticity`
   - `ContentAuthenticityCache`
   - `C2PA.Manifest`
   - `EncoderHost`
   - `export`
   - isteğe bağlı: `ExporterMPEG4`, `ExportSettings`, `MZ.ExportEncoderManager`
4. Panel menüsü → **Create Log File** (günlük dosyası oluştur) (bir kez). Bundan sonra günlük canlı olarak şuraya yazılır:

   ```text
   macOS:   ~/Library/Preferences/Adobe/Premiere Pro/<version>/logs/Premiere Pro Log.txt
   Windows: %AppData%\Adobe\Premiere Pro\<version>\logs\Premiere Pro Log.txt   (unverified, see below)
   ```

   `<version>` ana sürüm klasörüdür, örneğin `27.0`. (Windows yolu doğrulanmadı, aşağıya bak.)
5. Kısa bir dışa aktarma başlat (birkaç saniye yeter). Takılana kadar bekle, sonra iptal et.
6. Sonucu oku:

   ```bash
   python3 scripts/premiere_log_check.py            # finds the newest log automatically
   ```

   ya da elle:

   ```bash
   grep -E "ContentCred|ContentAuth|EncoderHost|ingredient|Exporter" \
     ~/Library/Preferences/Adobe/"Premiere Pro"/27.0/logs/"Premiere Pro Log.txt" | tail -40
   ```

Denemenin son satırı `Begin - GetPlaceholderManifest` ise sende bu hata var.
Değilse lütfen bir "New log signature" (yeni günlük imzası) issue'su aç. Sende başka
bir sorun olabilir.

<a id="step-2--find-the-sources-that-carry-c2pa"></a>
## Adım 2 — C2PA taşıyan kaynakları bul

C2PA nasıl saklanır:

| Kapsayıcı | Manifest nerede durur |
|---|---|
| MP4 / MOV / M4A | kullanıcı türü `d8fec3d6-1b0e-483c-9297-5828877ec481` olan, en üst düzeyde bir `uuid` kutusu (Flow/Veo dosyalarında `ftyp`'nin hemen arkasındadır) |
| MP3 | bir JUMBF manifest deposu taşıyan bir ID3v2 `GEOB` çerçevesi (MIME `application/c2pa`) |
| hepsi | `63327061-0011-0010-8000-00AA00389B71` ("c2pa") türünde bir JUMBF açıklama kutusu `jumd` |

Medya klasörünü tara (yalnız okur, yalnız işaretlenen dosyaları yazar):

```bash
python3 scripts/c2pa_scan.py "/path/to/project/media" > c2pa_report.tsv
```

Örnek çıktı:

```text
C2PA	mp4-uuid	/path/to/project/media/clips/shot_010.mp4
C2PA	id3-geob	/path/to/project/media/voice/dialogue_01.mp3
# scanned=382 c2pa=… maybe=0 clean=… errors=0
```

Tarayıcı dosyanın **yapısını** okur. MP4/MOV'da en üst düzey kutuları tek tek
gezer, MP3'te ID3 etiketini çözümler. Sıkıştırılmış ses/görüntü verisinin içinde
hiç arama yapmaz, çünkü orada her bayt deseni tesadüfen çıkabilir. Gerçek bir
projede, `c2pa`/`jumb` için ham bayt araması 340 temiz remux'tan 1'ini yanlışlıkla
işaretledi. `MAYBE` satırları yalnız başka biçimlerde (WAV, görseller…) ve yalnız
gevşek bir bayt deseni eşleştiğinde çıkar. `--strict` bunları gizler.

Yalnız **dışa aktardığın sekansta kullanılan** kaynakları düzeltmen gerekir.
Sadece kutularda (bin) duran C2PA'lı dosyalar bileşen (ingredient) sayılmaz.

İstersen başka nedenleri elemek için tek bir dosyayı klasik yolla da incele:

```bash
ffprobe -v error -show_format -show_streams "shot_010.mp4"
# check: r_frame_rate == avg_frame_rate (constant frame rate), pix_fmt, audio sample_rate,
# no attached_pic, no ffprobe errors
```

Kontrol et: `r_frame_rate == avg_frame_rate` (sabit kare hızı), `pix_fmt`, ses
`sample_rate`, `attached_pic` yok, ffprobe hatası yok.

<a id="test-matrix"></a>
## Test tablosu

Kısa test sekansları (1–8 sn), Premiere Pro 27.0.1, macOS, H.264 ön ayarı. 1. ve 2.
satırlar 26.5.3'te de tekrarlandı. "Log" sütunu, `premiere_log_check.py`'nin yazdığı sonuçtur.

| # | Kaynak medya | "Apply Content Credentials preferences at export" | Log | Sonuç |
|---|---|---|---|---|
| 1 | Özgün Flow MP4 + ElevenLabs MP3 (ikisinde de C2PA var) | işaretli ya da işaretsiz | `hasCRInfo=1 ingredients=2` → `Begin - GetPlaceholderManifest`, End yok | **takılır** |
| 2 | Yalnız özgün Flow MP4 (C2PA) | işaretli ya da işaretsiz | `hasCRInfo=1 ingredients=1` → `Begin - GetPlaceholderManifest`, End yok | **takılır** |
| 3 | Aynı klibin C2PA'sız remux'u | **işaretli** | `hasCRInfo=0 ingredients=0` → `Begin - GetPlaceholderManifest`, End yok | **yine takılır** |
| 4 | Aynı klibin C2PA'sız remux'u | **işaretsiz** | `ingredients=0` → `Mediacore Exporter has been started` → `Exporter finished in : 1.25474 seconds. Result code: 0` | **1,25 sn'de dışa aktarıldı** |

Bundan ne çıkıyor:

- Kaynaklardan biri bile C2PA taşıyorsa Premiere, onay kutusu ne olursa olsun çıktıyı
  imzalar → takılır (1–2. satırlar).
- Content Credentials'ı sen kendin istersen, hiç bileşen olmasa bile imzalayıcı
  takılır (3. satır). Hata imzalayıcıda, yapay zekâ dosyalarında değil.
- **İkisi birden** gerekir: C2PA'sız kaynaklar **ve** işaretsiz onay kutusu (4. satır).

**Tam bir filmde saha doğrulaması** (Premiere Pro 27.0.1, macOS, 21 dakikalık
4K zaman çizelgesi):
- **Önce:** özgün kaynaklar, kutu işaretli. Günlük
  `hasCRInfo=1 … ingredients=226` gösterdi ve `validated ingredient 225 of 226`
  satırından sonra durdu.
- **Sonra:** 340 kaynak remux edildi ve md5 ile doğrulandı, proje kopyası
  yeniden bağlandı, kutu işaretsiz. Günlük `hasCRInfo=0 crInfoProcessed=1
  ingredients=0` gösterdi, ardından `Exporter finished in 430.889 seconds.
  Result code: 0` (H.264 3840×2160, 24p, donanım kodlayıcı). 645 klibin hepsi
  özgün sekansla aynıydı.

<a id="workaround-step-by-step"></a>
## Adım adım geçici çözüm

Aşağıdaki adımların hiçbiri özgün medyanı ya da projeni değiştirmez veya silmez.

1. **Proje dosyasını yedekle.** `MyFilm.prproj` dosyasını
   `MyFilm_backup_YYYYMMDD-HHMM.prproj` adıyla kopyala ve kopyayı doğrula
   (macOS'ta `md5 MyFilm.prproj MyFilm_backup_*.prproj`,
   Windows'ta `Get-FileHash`).
2. Medya klasörünü **tara**: `python3 scripts/c2pa_scan.py MEDIA_ROOT`.
3. Etkilenen dosyaları, alt klasör düzeni aynı kalacak şekilde yeni bir klasöre
   **aynala**. Bunlar C2PA'sız, kayıpsız akış kopyaları olur:

   ```bash
   scripts/c2pa_mirror.sh --dry-run MEDIA_ROOT MEDIA_ROOT_noC2PA   # look first
   scripts/c2pa_mirror.sh           MEDIA_ROOT MEDIA_ROOT_noC2PA | tee mirror_log.tsv
   ```

   İlk satır yalnız ne yapılacağını gösterir (önce bak). Betik her dosya için şunu çalıştırır:

   ```bash
   # MP4 / MOV / M4A
   ffmpeg -n -i in.mp4 -map 0 -c copy -map_metadata -1 -movflags +faststart out.mp4
   # MP3
   ffmpeg -n -i in.mp3 -map 0:a -c copy -map_metadata -1 -id3v2_version 0 out.mp3
   ```

   Sonra şunları denetler: kopyanın görüntü ve ses paketlerinin md5'i özgün dosyayla
   aynı mı (`ffmpeg -i X -map 0:v -c copy -f md5 -`), akış listesi aynı mı, hiç C2PA
   manifest'i kalmış mı. Ancak bunlardan sonra kopyanın adı `name.partial.ext`'ten
   `name.ext`'e çevrilir. Var olan dosyaların üzerine asla yazılmaz, hiçbir şey
   silinmez. `OK` ile başlayan satırlar bütün denetimlerden geçmiştir.
4. **Projenin bir kopyasını oluştur** (örneğin `MyFilm_noC2PA.prproj`) ve Premiere'de
   **kopyayı** aç.
5. **Kopyayı yeniden bağla (relink).** Az klip varsa Premiere'in kendi Link Media
   özelliğini kullan. Proje **kopyasında**:
   1. Project (Proje) panelinde etkilenen klipleri seç (`mirror_log.tsv` içindeki
      dosya adları) → sağ tık → **Make Offline…** (çevrimdışı yap) →
      **"Media Files Remain on Disk"** (medya dosyaları diskte kalsın) seçeneğini seç.
      ⚠️ Medya dosyalarını silen seçeneği asla seçme.
   2. Bunlardan birine sağ tıkla → **Link Media…** (medyayı bağla) → **Locate** (bul) →
      `MEDIA_ROOT_noC2PA` içindeki aynı dosyaya git → **OK**.
      "Relink others automatically" (diğerlerini otomatik yeniden bağla) işaretli kalsın:
      Premiere geri kalanları ada ve göreli klasöre göre bulur.
   Link Media, Premiere'in önbelleğe aldığı C2PA durumunu kendisinin yenilemesini
   sağlar. Ne yaptığını da görebilirsin.

   **Büyük projeler (yüzlerce klip): proje dosyasının bir kopyasını yeniden yaz.**
   Birkaç dosya için Link Media yeterli. Yüzlerce dosya için `prproj_relink.py`
   betiğini kullan. 4. adımı atla (kopyayı betik kendisi oluşturur), projeyi
   Premiere'de kaydedip kapat, sonra çalıştır:

   ```bash
   python3 scripts/prproj_relink.py --dry-run MyFilm.prproj MEDIA_ROOT MEDIA_ROOT_noC2PA   # look first
   python3 scripts/prproj_relink.py           MyFilm.prproj MEDIA_ROOT MEDIA_ROOT_noC2PA
   ```

   İlk satır yalnız ne yapılacağını gösterir (önce bak). Betik, özgün projenin
   yanına `MyFilm_noC2PA.prproj` dosyasını yazar ve hiçbir dosyanın üzerine
   yazmaz. Bir kopyada hâlâ C2PA varsa ya da medya bağlantıları dışında bir şey
   değişecekse hiçbir şey yazmadan durur. Yeni projeyi aç ve 6. adımdan devam
   et. `NOCOPY` satırları, kopyası olmayan C2PA'lı dosyalardır. Yalnız dışa
   aktardığın sekansta kullanılıyorlarsa önemlidir.

   Neyi, neden değiştiriyor: `.prproj` gzip ile sıkıştırılmış bir XML
   dosyasıdır. Her `<Media>` öğesi kendi dosyasının C2PA durumunu
   önbellekte tutar. Bu yüzden **yalnız yolları değiştirmek yetmez**: Premiere
   klibi imzalı saymaya devam eder. Betik, C2PA'sız kopyası olan her medya
   öğesinde şunları yapar:
   - `ActualMediaFilePath`, `FilePath` ve `RelativePath` alanlarını yeni dosyaya çevirir;
   - `ContentCredentialsInfo` ve `CCManifestLocation` alanlarını kaldırır;
   - `CCFileModTime` alanını yeni dosyanın değiştirilme zamanına ayarlar
     (mikrosaniye cinsinden: tam saniye olarak Unix zamanı × 1.000.000).

   Yeni içe aktarılmış temiz bir klip tam olarak böyle görünür: CC alanları yok,
   `CCFileModTime` = dosyanın değiştirilme zamanı. Aynı dosyaya birden fazla
   medya öğesi bağlı olabilir; hepsinin değişmesi gerekir.

   **Ne kadar test edildi:** Bu yöntem yukarıdaki 21 dakikalık 4K filmde
   kullanıldı. Betik sonradan yazıldı. O filmin projesinin bir kopyasında
   çalıştırıldığında, etkilenen 441 medya öğesinin hepsinde, başarıyla dışa
   aktarılan projeyle aynı bağlantıları, C2PA alanlarını ve zaman damgalarını
   üretti. Betiğin kendi çıktısı henüz Premiere'de açılmadı; bu yüzden 6. adımı
   dikkatle yap. Windows'ta test edilmedi.
6. **Zaman çizelgesini kontrol et**: çevrimdışı medya yok, klip sayısı aynı, süre aynı.
   Birkaç kesmeyi özgün projeyle karşılaştırarak gözden geçir.
7. **Dışa aktarmadan önce ön ayarı (preset) kontrol et.** Özel ön ayarlarda ses
   bazen kapalı olur. O zaman dışa aktarma özeti "Audio: No audio available"
   (ses yok) der, günlükte de `Audio export is set to 0` yazar. Çözünürlüğü ve
   kare hızını da kontrol et.
8. **File → Export → Media** (Dosya → Dışa Aktar → Medya) ile **dışa aktar**.
   **"Apply Content Credentials preferences at export" seçeneğinin işaretsiz** olduğundan
   emin ol (dışa aktarma ayarlarında, General / Content Credentials (Genel / İçerik
   Kimlik Bilgileri) bölümünde). Günlükte artık `PrepareContentCredentials:
   hasCRInfo=0 crInfoProcessed=1 ingredients=0` ve ardından `Exporter finished …
   Result code: 0` görmelisin.
9. Dışa aktarılan dosyada birkaç MP3 diyalog klibinin **dudak senkronunu kontrol et**.
   MP3 remux'u ID3 ve Xing/LAME bilgi başlıklarını yeniden yazar. Bizim testlerimizde
   akışlar md5 olarak aynıydı, ama kısa bir dinleme pek zaman almaz.
10. Özgün dosyaları ve özgün projeyi sakla. Adobe çalışan bir düzeltme yayınlayınca
   onlara geri dön.

<a id="myths-we-ruled-out"></a>
## Elediğimiz yanlış inanışlar

"100%" yazısı, karelerin bittiği ve MP4 muxer'ının yapay zekâ sesinde ya da zaman
damgalarında tıkandığı fikrini akla getiriyor. Günlüğü okumadan önce yaygın önerileri
taranmış 382 kaynak dosya (MP4 + MP3) üzerinde denedik. Bunların hiçbiri neden değildi.
Hiçbiri de tek başına dışa aktarmayı düzeltmedi:

| Teori | Ne bulduk |
|---|---|
| Yapay zekâ kliplerinde değişken kare hızı (VFR) | Bütün klipler CFR'ydi (`r_frame_rate == avg_frame_rate`). |
| 44.1 kHz ile 48 kHz ses uyumsuzluğu | MP3'süz, tek bir 48 kHz görüntü klibi de dondu. |
| Bozuk PTS/DTS zaman damgaları | ffprobe hatası yok. C2PA gidince md5'i aynı olan remux sorunsuz dışa aktarılıyor. |
| Muxer / `moov` atomunun yeri | Günlük, kodlayıcının **hiç başlamadığını** gösteriyor. Muxer'a hiç gelinmedi. |
| Her şeyi libx264 ile yeniden kodlamak | Gereksiz ve kayıplı. Yalnız yeniden kodlama da C2PA'yı attığı için "çalışıyor". Stream copy aynı işi kayıpsız yapar. |
| Ses ve görüntüyü ayrı ayrı dışa aktarmak | Yalnız görüntü ve yalnız ses dışa aktarmaları da aynı şekilde dondu. |
| Wi-Fi kapalı / yeniden başlatma / Media Encoder / ProRes / donanım ya da yazılım kodlaması | Değişiklik yok. |
| Yalnız "Apply Content Credentials…" kutusunun işaretini kaldırmak | Zaman çizelgesinde C2PA'lı kaynaklar varken yetmez. |

Bu önerilerin işe yarayan kısmı, yani `-map_metadata -1` ile remux, örnekleme hızı ya
da zaman damgaları yüzünden değil, remux C2PA `uuid` kutusunu attığı için işe yarar.
**Bir şeyi yeniden kodlamadan önce trace log'u oku.**

<a id="windows-notes-unverified"></a>
## Windows notları (doğrulanmadı)

Bunu yalnız macOS'ta tekrarladık. Windows'ta her şeyin aynı olması beklenir, ama
**bunların hiçbiri henüz bizim tarafımızdan doğrulanmadı**:

- Konsol: Premiere'de **Ctrl+F12**, aynı Trace Volume View.
- Günlük yolu: `%AppData%\Adobe\Premiere Pro\<version>\logs\Premiere Pro Log.txt`.
- Tarayıcı ve günlük denetleyici düz Python 3'tür, değiştirmeden çalışmaları beklenir
  (`py scripts\c2pa_scan.py D:\Film\media`).
- `scripts/c2pa_mirror.ps1`, aynalama betiğinin PowerShell sürümüdür. **Test edilmedi**.
  Önce `-DryRun` ile çalıştır.

Windows'ta denersen lütfen bir "Version report" (sürüm raporu) issue'su aç.

<a id="vendor-fix-status"></a>
## Üreticinin düzeltme durumu

- Adobe, sorunu Adobe Community'deki *"Issues with Validating Ingredients"*
  başlıklı konuda kabul ediyor (Aralık 2026). Adobe çalışanları *olası* bir düzeltme
  olarak **Premiere Pro (Beta) 27.1.66** ve **Adobe Media Encoder (Beta) 27.1.65**
  sürümlerini gösteriyor. Alternatif olarak 26.3.2 / 26.2.2 sürümüne geri dönmekten de
  söz ediyorlar.
- **İkisini de doğrulamadık.** Bir Beta ya da kararlı sürümü denersen lütfen sonucu
  (sürüm, işletim sistemi, çalışıyor / hâlâ takılıyor, günlük alıntısı) "Version report"
  issue şablonuyla bildir. Sonuçları
  [`docs/version-reports.md`](docs/version-reports.md) dosyasında takip ediyoruz.
- Üreticinin düzeltmesi senin için çalıştığı anda onu bu geçici çözüme tercih et:
  kaynak bilgilerin bozulmadan kalır.

<a id="transparency--ethics"></a>
## Şeffaflık / etik

Bu depo bir **yazılım hatası** için geçici bir çözümü anlatır. Yapay zekâ kullanımını
gizlemek için bir araç ya da rehber **değildir**. Kullanmadan önce lütfen bunu oku.

- **Neyi siliyorsun.** C2PA Content Credentials, makinenin okuyabildiği bir kayıttır.
  Bu kayıt, başka şeylerin yanında, bir dosyanın yapay zekâ ile üretildiğini ya da
  düzenlendiğini söyler. Manifest olmadan remux yapmak bu kaydı kopyalardan, dolayısıyla
  son dışa aktarmadan da siler.
- **Özgün dosyalarını sakla.** Betikler kaynak dosyalara asla dokunmaz. Onları ve özgün
  projeyi sakla. Malzemenin nereden geldiğinin kanıtı onlardır.
- **Görünmez filigranlar kalır.** Piksellerin ya da sesin kendisine gömülü yapay zekâ
  filigranlarına (örneğin Google'ın **SynthID**'si) stream copy dokunmaz. Kaynak bilgisi
  meta verisini silmek, yapay zekâ medyasını "yapay zekâ değil" yapmaz.
- **Yayınladığın yerde yapay zekâ kullandığını belirt.** YouTube'da, geçerliyse
  **"Altered or synthetic content"** (değiştirilmiş ya da yapay içerik) sorusuna *Yes*
  (Evet) de (YouTube Studio → upload → Details → "Altered content"). Açıklamada hangi
  araçları kullandığını yaz (örneğin "Animasyon Google Flow ile üretildi; sesler
  ElevenLabs ile"). Yayın yaptığın her platformun kurallarına ve yaşadığın yerin
  yasalarına uy.
- **Yapabiliyorsan kimlik bilgilerini yeniden ekle.** Araçların yeniden güvenilir
  biçimde imzalayabildiğinde Content Credentials açıkken dışa aktar.
- **Bunu yapay zekâ medyasını insan yapımı gibi göstermek, platform etiketlemesinden
  kaçmak ya da birini kandırmak için kullanma.** Yapay zekâ kullanımını gizlemeyi
  amaçlayan katkılar (örneğin piksel filigranlarını silmek) kabul edilmez.

<a id="scripts"></a>
## Betikler

| Betik | Ne yapar | Yazar mı? |
|---|---|---|
| `scripts/c2pa_scan.py` | C2PA taşıyan medya dosyalarını yapıya bakarak listeler: MP4 `uuid` kutusu, MP3 ID3 `GEOB` çerçevesi, diğer biçimlerde JUMBF. `--help` | asla |
| `scripts/premiere_log_check.py` | Premiere'in trace log'undaki her dışa aktarma denemesini sınıflar (HANG / FINISHED). Dosya yollarını yazmaz. `--help` | asla |
| `scripts/c2pa_mirror.sh` | macOS/Linux: kayıpsız, C2PA'sız aynalama; md5 ile doğrulanır, asla üzerine yazmaz, asla silmez. `--help`, `--dry-run` | yalnız DST içinde yeni dosyalar |
| `scripts/prproj_relink.py` | C2PA'sız kopyalara bağlı yeni bir proje dosyası yazar ve önbellekteki C2PA durumunu kaldırır. `--help`, `--dry-run` | yalnız tek bir yeni `.prproj` |
| `scripts/c2pa_mirror.ps1` | Aynalamanın Windows PowerShell sürümü. **Test edilmedi.** `Get-Help .\c2pa_mirror.ps1`, `-DryRun` | yalnız DST içinde yeni dosyalar |

Gerekenler: Python 3.8+ (yalnız standart kütüphane), `PATH` üzerinde `ffmpeg` ve
`ffprobe` (macOS: `brew install ffmpeg`; Windows: `winget install ffmpeg`).

Günlük denetleyiciyi denemek için temizlenmiş bir örnek günlük
[`tests/sample_premiere_log.txt`](tests/sample_premiere_log.txt) dosyasında:

```bash
python3 scripts/premiere_log_check.py tests/sample_premiere_log.txt
```

## Bir yapay zekâ asistanıyla kullan

| Asistan | Okuduğu dosya |
|---|---|
| Claude Code / Claude Agent Skills | [`SKILL.md`](SKILL.md) (bu klasörü `~/.claude/skills/` içine ya da bir projenin `.claude/skills/` klasörüne kopyala) |
| OpenAI Codex CLI, AGENTS.md'yi tanıyan diğer ajanlar | [`AGENTS.md`](AGENTS.md) |
| Gemini CLI | [`GEMINI.md`](GEMINI.md) |
| GitHub Copilot | [`.github/copilot-instructions.md`](.github/copilot-instructions.md) |
| ChatGPT, Gemini, Claude (sohbet uygulamaları) | [`prompts/system-prompt.md`](prompts/system-prompt.md) dosyasını özel talimat / sistem istemi olarak yapıştır |

Hepsi `SKILL.md` içindeki aynı yönteme yönlendirir.

<a id="contributing"></a>
## Katkıda bulunmak

Yeni Premiere / Media Encoder sürümleri, Windows sonuçları, başka yapay zekâ üreticileri
(Firefly, Runway, Sora, Midjourney video, Suno, …) ve yeni günlük imzaları çok
hoş karşılanır. Bkz. [`CONTRIBUTING.md`](CONTRIBUTING.md).

<a id="license"></a>
## Lisans

[MIT](LICENSE). Adobe, Google, ElevenLabs ya da C2PA ile bağlantılı değildir ve onlar
tarafından onaylanmamıştır. Bütün ürün adları sahiplerinin ticari markalarıdır.
