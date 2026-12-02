# 2D Sprite Maker

Tarayıcıda bir oyun karakteri tasarla, hareketini düzenle ve şeffaf sprite’lar olarak dışa aktar. **Volumetric Engine**, karakteri bir kez 3B olarak kurar. Pozu, kamerayı veya kare sayısını değiştirdiğinde aynı karakteri CPU üzerinde yeniden piksel sanatı olarak çizer. Hazır karakterleri ve hareketleri API anahtarı olmadan deneyebilirsin.

| Cinder Vow | Meridian Seer | Thorn Courier |
| :---: | :---: | :---: |
| <img src="examples/organic/presets/heavy-sword-attack.gif" width="192" alt="Cinder Vow kalkanını kaldırıp ağırlığını ön ayağa aktararak kılıcını savuruyor"> | <img src="examples/organic/presets/spell-casting.gif" width="192" alt="Meridian Seer asasını kaldırıyor ve serbest eliyle büyüyü yönlendiriyor"> | <img src="examples/organic/presets/sprint.gif" width="192" alt="Thorn Courier öne eğilerek koşarken pelerini geride dalgalanıyor"> |
| Ağır kılıç saldırısı | Büyü yapma | Sprint |

Bu üç animasyon, stüdyonun 96×96 pikselde ürettiği 12’şer kareden oluşuyor. [16 hareketin GIF galerisi](examples/organic/presets/) · [Karakterlerin dört yönden görünümü](examples/volumetric/turnarounds.png)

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
3. **Animation Studio** ekranında **Heavy sword attack** ve **12 kare** seç. Zaman çizelgesinde hazırlık pozuna gel. **Edit key poses** ile kalça yüksekliğini değiştirip yeni bir klip oluştur.
4. **Export** ekranından **Sprite pack** indir. ZIP içindeki `sheet.png` tüm kareleri, `animation.json` ise her karenin konumunu, süresini ve pivotunu içerir. `preview.gif` ile sonucu doğrudan oynatabilirsin.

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

31 otomatik test, hareketin farklı kare sayılarında aynı pozu vermesini, ayak temasını, karakter kimliğini ve dışa aktarılan kareleri de kapsar. Karşılaştırmaları yeniden üretmek için geliştirme ortamına Matplotlib kurup `python -m examples.benchmark_motion` çalıştır. Godot’un düzenlenmiş bir klibi içe aktardığı doğrulandı. Unity paketi dosya düzeyinde, OpenAI akışı ise kontrollü sağlayıcı yanıtlarıyla test edildi. [Doğrulama kaydı](docs/verification.md) · [Mimari](docs/architecture.md) · [MIT lisansı](LICENSE)
