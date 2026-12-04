# PixelAsset MCP / 2D Sprite Maker

**PixelAsset MCP v1.0.0-rc.1** — Yerel Docker tabanlı, AI ajanlarının karakter, animasyon ve büyü efekti üretebildiği 30 araçlı MCP motoru. [Hızlı kurulum ve gerçek ajan testi](docs/quickstart.md) · [Benchmark](docs/agent-benchmark.md). Bu sürüm yayın adayıdır; mevcut web stüdyosu aşağıda korunmaktadır.

## 2D Sprite Maker (web studio)

Tarayıcıda bir oyun karakteri tasarla, hareketini düzenle ve şeffaf sprite’lar olarak dışa aktar. **Volumetric Engine**, karakteri bir kez 3B olarak kurar. Pozu, kamerayı veya kare sayısını değiştirdiğinde aynı karakteri CPU üzerinde yeniden piksel sanatı olarak çizer. Hazır karakterleri ve hareketleri API anahtarı olmadan deneyebilirsin.

## V5 ile bir karakteri taslaktan animasyona taşı

![Beş farklı V5 karakterinin aynı 12 karelik yürüyüşü](examples/generative/walk.gif)

Soldan sağa **Lumen Moth**, **Kiln Cantor**, **Reed Pilot**, **Meridian Reader** ve **Coral Herald** aynı yürüyüşü yapıyor. Kanatlar, çan, geniş kenarlı şapka, uzun cübbe ve mercan dalları karakterlerin kendi 3B geometrisinde tanımlı. Her karakterin dört görünümü ve yürüyüşü aynı kayıtlı DNA’dan çizildi. [Dört yönden karşılaştır](examples/generative/turnarounds.png) · [32 px](examples/generative/native-32.png) · [96 px](examples/generative/native-96.png) · [256 px](examples/generative/native-256.png)

1. **Character Studio → Volumetric engine → Character design → Progressive V5** seç. **Mock** ile beş yerel tasarımı anahtarsız deneyebilir, **OpenAI** ile kendi tarifini ve isteğe bağlı referans görsellerini kullanabilirsin.
2. Beş taslaktan birini seç. **Develop** sıradaki aşamayı işler. **Finish selected design** kalan aşamaları sırayla tamamlar. Her aşama kaydedilir.
3. **Inspect** içinde bir parçayı gizle, kilitle, geometrisini düzenle veya yalnız o parçaya bir değişiklik tarifi ver. **Saved stages and revision history** ile eski bir aşamayı aç. **Download character design** DNA, dört görünüm, portre, kil modeli önizlemesi ve GLB içeren ZIP dosyasını indirir.
4. İnsansı tasarımını **Lock character** ile sabitle. **Animation Studio** içinde aynı karakterle V3 veya V4 klibi üret. Kamerayı ve kare sayısını yeniden örneklemek için yeni bir karakter üretmeye gerek yok. [Aşama aşama örnek](examples/generative/progression.png) · [V5 teknik rehberi ve sınırlar](docs/generative-design.md)

## V4 ile hareket ve efekt örnekleri

| Cinder Vow · Ağır kılıç darbesi | Meridian Seer · Ateş büyüsü | Thorn Courier · Kaçış |
| :---: | :---: | :---: |
| <img src="examples/artistic/heavy-strike/performance.gif" width="192" alt="Şövalye savuruştan önce kılıcı kaldırıyor, altın yay darbenin yönünü gösteriyor"> | <img src="examples/artistic/fire-release/performance.gif" width="192" alt="Büyücünün kitabının üstünde toplanan ateş ileri fırlıyor"> | <img src="examples/artistic/dodge/performance.gif" width="192" alt="Haydut dengesini alçaltıp yana çekiliyor"> |

Üçü de motorun ürettiği 96×96 piksellik, 12 karelik animasyonlar. V4’te hazırlık ve darbe pozlarının ekranda ne kadar kaldığını, bakışın eli ne kadar öncelediğini ve efektin hangi ekleme bağlandığını aynı klipte düzenleyebilirsin. [12 hareketin karşılaştırmaları](examples/artistic/) · [Karakterlerin dört yönden görünümü](examples/volumetric/turnarounds.png)

## Aynı saldırı üç nesilde

![Aynı şövalyenin 12 karelik saldırısı. Solda V2, ortada V3, sağda V4.](examples/artistic/heavy-strike/128.gif)

**Solda V2, ortada V3, sağda V4** var. Kamera, DNA ve oynatma süresi üçünde de aynı. V3’te şövalye dizini büküp ağırlığını aktarır. V4’te hazırlık pozu daha uzun kalır, kılıcın ucunun çizdiği yay temas karesinde görünür. Kılıç izini ve parçacıkları kapatıp yalnızca poz ve zamanlama farkını da izleyebilirsin. [Büyüde ışık açık ve kapalı](examples/artistic/fire-release/lighting.png) · [Yalnız kılıç izi ve kıvılcımlar](examples/artistic/heavy-strike/effects.gif) · [Ölçümler ve sınırlar](docs/artistic-motion.md)

## İlk sprite sheet’ini üret

Python 3.12 ile depo kökünde çalıştır. Windows PowerShell’de sanal ortamı etkinleştirmek için `.\.venv\Scripts\Activate.ps1` kullan.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn studio.app:app --host 127.0.0.1 --port 3000
```

1. **Character Studio** ekranında sağlayıcı olarak **Mock**, motor olarak **Volumetric engine** seç. Karakter açıklamasına `knight` yaz, çözünürlüğü **96** yap ve beş konsept üret. [Stüdyoyu aç](http://127.0.0.1:3000)
2. Bir konsept seç. **Inspect** ile modeli ve piksel çıktısını karşılaştır, malzemeleri düzenle, ardından **Lock character** ile animasyonda kullanacağın karakteri sabitle.
3. **Animation Studio** ekranında **Heavy sword attack** ve **12 kare** seç. **Artistic direction → Enable V4 artistic motion** kutusunu aç. **Dark Fantasy** ve **Powerful** seçip animasyonu üret.
4. **Render pass** menüsünden V3 ile V4’ü karşılaştır. **Edit events and effects** içinde bir olayın başlangıcını sürükle, rengini değiştir ve **Render as new clip** ile yeni sürümü kaydet. **Resample saved motion** kayıtlı planı başka bir açıdan veya kare sayısıyla yerel olarak çizer.
5. **Export** ekranından **Sprite pack** indir. ZIP içindeki `sheet.png` tüm kareleri, `animation.json` ise her karenin konumunu, süresini ve pivotunu içerir. `preview.gif` ile sonucu doğrudan oynatabilirsin.

## Aynı yürüyüş, iki hareket sistemi

Aşağıda aynı büyücü, aynı kamera açısından ve aynı 12 anda çizildi. **Solda önceki hareket sistemi, sağda organik hareket motoru** var. Asa taşıyan kolun salınımını ve gövdenin destek ayağına doğru kayışını karşılaştır.

<img src="examples/organic/arcanist/128/12.gif" width="384" alt="Büyücünün 12 karelik yürüyüşü, solda eski ve sağda organik hareket sistemiyle yan yana">

**Inspect motion** iskeleti, yere basan ayağı, ağırlık merkezi izini ve ekipmanın ucunun izlediği yolu gösterir. **Resample saved motion** ile aynı hareket planını başka bir kamera açısından veya 32 kareyle yeniden çizebilirsin. Bu işlem yereldir. Üç karakter için 64–256 piksel ve 8–64 kare aralığında 72 karşılaştırma bulunur. [Hareket raporu](docs/organic-motion.md) · [Ayak ve eklem grafikleri](examples/organic/arcanist/trajectories.png) · [Karşılaştırma arşivi](examples/organic/)

## Hangi motoru seçmeli?

| Motor | Ne zaman kullanılır? | Karakteri nasıl üretir? |
| --- | --- | --- |
| **Volumetric engine** | Aynı karakteri farklı açılardan çizmek, zırhı veya pelerini ayrı düzenlemek için | Karakter DNA’sından 3B geometri kurar. 23 eklemli iskelet, ayak teması ve kumaş hareketi çözülür, ardından model sınırlı bir paletle piksel ızgarasına çizilir. |
| **Rig engine** | 2B şekilleri, kemikleri ve renkleri doğrudan düzenlemek için | Katmanlı piksel geometrisini ve poz anahtarlarını JSON tanımından çizer. |
| **Image engine** | Referans görsellerden üretim yapmak için | Kaydedilmiş karakter görünümlerini sağlayıcıya referans olarak iletir. Kareler arasındaki tutarlılık model çıktısına bağlıdır. |

**Mock** yerel örnekleri çalıştırır. Kendi karakter veya hareket tarifini AI ile yorumlatmak için **Settings** ekranından OpenAI anahtarını gir. Planlama ve görsel değerlendirme `gpt-4.1`, görsel üretimi `gpt-image-1` erişimi gerektirir. Volumetrik motorda bir hareket planı kaydedildikten sonra kareleri stüdyo üretir. [Volumetrik motor](docs/volumetric.md) · [2B karakter ve animasyon şeması](docs/dsl.md)

## Oyuna aktarım

| Hedef | Pakette ne var? |
| --- | --- |
| **Sprite pack** | Şeffaf PNG kareleri, yatay, dikey veya ızgara düzeninde sprite sheet, animasyon JSON’u ve GIF önizlemesi. Volumetrik kliplerde karakter DNA’sı ve hareket planı da pakete girer. |
| **Godot 4** | Paketi proje klasörüne aç ve `animation.tres` dosyasını bir `AnimatedSprite2D` düğümünün `sprite_frames` alanına ata. |
| **Unity 2022.3 LTS** | Paketi `Assets` altında aç. `animation.json` dosyasını seç ve **Assets → Import Sprite Maker Animation** komutunu çalıştır. Projede içe aktarma betiğinin tek kopyasını tut. |

V4 klibinde **Include artistic PNG passes** seçeneğini açarsan karakter, ışık, gölge, iz, parçacıklar ve görünür karakter katmanları ayrı PNG dizileri olarak pakete eklenir. Birleştirme sırası `passes/composition.json` içindedir.

Volumetrik dışa aktarımda isteğe bağlı GLB, karakterin dinlenme pozundaki modelini içerir. Şeffaf katman görselleri dört ana görünüm için alınabilir.

## Docker ve geliştirme

```sh
docker build -t sprite-maker .
docker volume create sprite-data
docker run --rm -p 127.0.0.1:3000:3000 -v sprite-data:/app/data sprite-maker
```

Projeler SQLite’ta saklanır. Tarayıcının sahiplik çerezi projelere erişim sağlar. API anahtarları bir saat boyunca sunucu belleğinde tutulur. Dağıtımda tek Uvicorn worker kullan, veri dizinini kalıcı tut ve HTTPS ters vekilinin arkasında `SPRITE_HTTPS=1` ayarla. Özel bir kök sertifika kullanan derleme ortamları, güvenilen CA paketini BuildKit’in `build_ca` secret’ı ile verebilir. [Ortam ayarları](.env.example)

```sh
python -m unittest discover -s tests -v
```

50 otomatik test, aşamadan devam etmeyi, kilitli parçaları, geometri bütçesini, yüzeye bağlı ayrıntıları, hareketin farklı kare sayılarında aynı pozu vermesini, ayak temasını, karakter kimliğini ve dışa aktarılan kareleri de kapsar. Beş V5 tasarımını ve yürüyüş GIF’ini yeniden üretmek için `python -m examples.benchmark_design` çalıştır. V4 karşılaştırmalarını yeniden üretmek için `python -m examples.benchmark_artistic` çalıştır. V3 tanı grafiklerini yeniden üretmek için Matplotlib kurup `python -m examples.benchmark_motion` çalıştır. Godot’un düzenlenmiş bir klibi içe aktardığı doğrulandı. Unity paketi dosya düzeyinde, OpenAI akışı ise kontrollü sağlayıcı yanıtlarıyla test edildi. [Doğrulama kaydı](docs/verification.md) · [Mimari](docs/architecture.md) · [MIT lisansı](LICENSE)
