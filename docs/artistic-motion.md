# V4 · Sanatsal hareket ve piksel işleme

V4, kaydedilmiş bir V3 koreografisini aynı karakter, kamera ve süreyle yeniden sahneler. Şövalyenin kılıcını savurmadan önce beklemesi, darbe karesinde kılıcın geniş bir yay çizmesi ve büyücünün kitabının üzerinde ateş toplanması yerel CPU çıktılarıdır. Stüdyoda **Artistic direction** açıldığında etkinleşir. V2 ve V3 görüntüleri aynı klibin **Render pass** menüsünden alınabilir. [Ağır darbe](../examples/artistic/heavy-strike/96.gif) · [Ateş büyüsü](../examples/artistic/fire-release/96.gif)

## Plan, poz ve zamanlama

| Bileşen | Sorumluluğu |
| --- | --- |
| `art/plan.py` | Pydantic ile doğrulanan `artistic-motion/1`, özgün `organic/1` planını `base` içinde saklar. `art` alanı profil, ifade, genlikler, olaylar, poza özgü vurgular ve piksel düzeltmelerini taşır. |
| `art/pose.py` | Her anahtar pozda elin gövdeye göre yatay açıklığını ve kılıcın piksel ızgarasına düşen örnek noktalarını ölçer. Birkaç sınırlı bilek dönüşünü karşılaştırır. Gövde, destek, bakış ve iki elin hedeflerini değiştirerek sonucu V3 IK çözücüsüne verir. |
| `Clock` | Hazırlık, temas ve toparlanmaya ayrı süre ayırır. Darbeye giriş sıkışır ve temas pozu tutulur. Göz ve destek eli ayrı zamanlarda varabilir. Ayaklar ve ekipman aynı çözülmüş pozu kullanır. |
| `art/render.py` | Kamera, boyut ve şiddet için sahneyi derler. Poz örneklerini önbelleğe alır. Yumuşak yüzeylerin hacmini yaklaşık koruyarak dikiş uçlarında sıfırlanan bir deformasyon uygular. Kumaş, saç, deri ve tenin esnekliği farklıdır. Sert ekipman bu adımın dışındadır. |
| `art/effects.py` | Olay yaşından, tohumdan ve eklem dönüşümünden şerit, parçacık ve yerel ışık üretir. İstenen herhangi bir kare, önceki kareleri çizmeden hesaplanabilir. |
| `art/export.py` | Kaydedilmiş DNA, kamera, zaman çizelgesi, kare değişiklikleri ve planla şeffaf geçişleri yeniden çizer. |

Koreografi süresi saniye, poz ve olay zamanları 0–1 aralığında, eklem ofsetleri santimetredir. Olayın `span` değeri de normalleştirilmiş süredir. Organik hazırlık kontrolü üst gövdenin saatini değiştirdiğinde, pozlar ve bağlı olaylar ters zaman eşlemesiyle aynı vuruşta kalır. Yürüme teması ise ayağın fiziksel hareket saatini izler. Tek atımlık klip döngüye çevrilirse toparlanmaya yer açılır ve olay zamanları yeni klibe taşınır.

**Ones** (yeni planlarda varsayılan) sürekli örnekler. Zaman eşlemesi, anahtar pozları ve kasıtlı beklemeleri koruyan monoton kübik Hermite eğrisi kullanır; geçişlerde hız süreklidir ve döngünün birleşiminde iki uç aynı eğime sahiptir. Önceden kaydedilmiş `twos` ve `mixed` seçimleri korunur. **Twos** yazılmış hareket süresinde saniyede 12 pozluk bir ızgara kullanır. **Mixed** bunu seçili hazırlık ve yerleşme aralıklarına uygular. Kare sayısı kaç kez örnek alınacağını, dışa aktarım FPS’si ise örneklerin ne hızla oynatılacağını belirler. Kayıtlı planı 8, 12 veya 64 kare için tekrar kullanmak mümkündür. Çok seyrek örneklenen bir dizide kısa bir olayı iki örnek arasında kaçırmak hâlâ mümkündür.

**Cinematic Pixel Art, Dark Fantasy, Stylized Action, Retro, Minimalist ve High Detail** poz genliğini, zamanlama karşıtlığını, esnemeyi, iz genişliğini, ışığı ve malzeme basamaklarını değiştirir. Retro karma pozlamada tüm hareketi basamaklandırır. `expression` kalça yüksekliği, öne eğim, bakış, ellerin açıklığı ve kaş çizgisini etkiler. `accents` bir faz için el hareketini, eğimi ve bakışı düzenler. Sonuç, kaydedilmiş organik plan ve DNA’dan ayrı tutulur. [Tam örnek plan](../examples/artistic/fire-release/motion.json)

## Efektler ve ışık

Desteklenen dokuz efekt türü `trail`, `charge`, `fire`, `lightning`, `projectile`, `sparks`, `dust`, `shockwave` ve `shield`. Her olayın başlangıcı, ömrü, eki, tohumu, gücü, rengi, derinlik davranışı ve ışık katkısı düzenlenebilir. İsteğe bağlı dört renkli rampa, boyut ve opaklık uçları, ofset, hız, ivme, yerçekimi ve türün desteklediği türbülans değerleri şemada yer alır. Örneğin aşağıdaki nesne planın `art.events` dizisinde kullanılabilir.

```json
{
  "event": "spell_release",
  "kind": "fire",
  "time": 0.62,
  "span": 0.24,
  "attachment": "left_hand",
  "space": "world",
  "offset": [-5, 12, 10],
  "velocity": [-49, 32, 59],
  "color": "#ff9953",
  "light": 1
}
```

`attached` yayıcıyı hareket eden eklemde tutar. `bone` hızı ve ivmeyi de eklemin yönüne çevirir. `world` çıkış konumunu olay başındaki eklemden alır. İz şeridi silah ucunun ve kabzanın geçmiş konumlarından oluşur. El veya ayak izinde uç ile dirsek ya da diz arasındaki parça kullanılır. Üçgenler karakterle aynı kameradan, piksel derinliğiyle sınanır. Küçük parçacık şekillerinde ortalama derinlik kullanılır.

Yüzey normali, yüzeyden yayıcıya uzaklık ve malzeme rampası sıcak veya soğuk ışığın hangi piksellere ulaşacağını belirler. Birden çok yayıcının katkısı toplanır. Yayıcı ve parçacık yoğunluğu bağımsızdır. Gölge ayak konumu ve yüksekliğinden üretilir. Sabit üçgen kimliği ve merkez normali, gölgelendirme basamaklarının kareden kareye değişimini azaltır. İsteğe bağlı tek piksellik düzeltme belirli çözünürlükte ekleme göre tanımlanır ve görünür yüzeyin katmanı ile derinliği uyuştuğunda uygulanır. [Işığın etkisi](../examples/artistic/lightning/lighting.png) · [Piksel sabitleme karşılaştırması](../examples/artistic/heavy-strike/refinement.png)

## Stüdyo ve dışa aktarım

**Artistic direction** altında görünümü seç. **Edit events and effects** ekranında süre çubuğuna tıklayıp olayın zamanını, ömrünü, türünü, eklemini, rengini veya gücünü değiştir. **Render as new clip** önceki sürümü projede tutar. **Edit organic key poses** aynı klibin kaynak koreografisine ulaşır. **Render pass** son görüntüyü, V2/V3 karşılıklarını, yalnız karakteri, yalnız efektleri ve görünür anatomik katmanları gösterir. Özel bir hareketin V2 karşılığı yoksa stüdyo bunu bildirir.

**Include artistic PNG passes** kareleri oyunda katmanlarla kullanmak içindir. Tüm dosyalar aynı tuval, indeks ve pivottadır. Şeffaf bir RGBA tuval üzerinde aşağıdaki sırada standart *source-over* kullanılır. PNG dosyaları düz alfa taşır. [Birleştirme kodu](../studio/volume/art/export.py)

| Sıra | Geçiş | İçerik |
| --- | --- | --- |
| 1 | `shadow` | Zemindeki temas gölgesi |
| 2 | `character` | Yönlü ve kenar ışığıyla gölgelenmiş karakter |
| 3 | `emissive` | Yerel ışıkla rengi değişen karakter piksellerinin opak son rengi |
| 4 | `trail` | Karakter tarafından örtülen parçaları çıkarılmış hareket izi |
| 5 | `particles` | Derinlik kuralını geçen ateş, kıvılcım ve diğer efekt pikselleri |

`character-lit` ikinci ve üçüncü geçişi, `effects` dördüncü ve beşinci geçişi hazır birleştirir. Aynı sahneye birleşik alternatif ile bileşenlerini birlikte eklemek rengi değiştirir. `body-*` dizileri karakterin görünür yüzeylerini içerir. Kameranın arkasında kalan geometri için başka açıdan render gerekir. Elle değiştirilen PNG, o karede tek bir `character` görseline dönüşür. Silinen kareler dışa aktarımda atlanır. PNG dizisi, normal sprite sheet, GIF, Unity ve Godot paketleri kayıtlı zaman çizelgesini kullanır.

## Görsel karşılaştırma

12 hareket, şövalye, büyücü ve haydut arasında dağıtıldı. Her hareket 64, 96, 128 ve 256 pikselde, 38° açıdan 12 kareyle çizildi. Aynı satırın üç sürümü aynı DNA, süre, kamera ve örnek anlarını kullanır. V2’de ağır darbe için Attack, iniş için Jump, sprint için Run seçildi. Bunlar eski motorun en yakın hazır hareketleridir. Tek atımlık GIF’ler karşılaştırmayı izlemeyi kolaylaştırmak için tekrar oynar. [Kıyaslama üreticisi](../examples/benchmark_artistic.py)

| Hareket | 96 pikselde V2 / V3 / V4 | Hareket | 96 pikselde V2 / V3 / V4 |
| --- | --- | --- | --- |
| Ağır darbe | [Şövalye](../examples/artistic/heavy-strike/96.gif) | Hızlı kesiş | [Haydut](../examples/artistic/slash/96.gif) |
| Ateş büyüsü | [Büyücü](../examples/artistic/fire-release/96.gif) | Yıldırım | [Büyücü](../examples/artistic/lightning/96.gif) |
| Nefes | [Büyücü](../examples/artistic/idle/96.gif) | Yürüyüş | [Şövalye](../examples/artistic/walk/96.gif) |
| Sprint | [Haydut](../examples/artistic/sprint/96.gif) | Kaçış | [Haydut](../examples/artistic/dodge/96.gif) |
| Kalkan | [Şövalye](../examples/artistic/defense/96.gif) | İniş | [Şövalye](../examples/artistic/landing/96.gif) |
| İsabet | [Haydut](../examples/artistic/hit/96.gif) | Ölüm | [Şövalye](../examples/artistic/death/96.gif) |

48 GIF Chromium’da kendi kodlanmış süreleriyle oynatıldı. Oynatma sırasında alınan görüntüler ve 96 pikseldeki tek tek kareler incelendi. Şövalyenin yedinci karesinde kılıcın süpürdüğü yay kalkanın üstünden geçiyor. Büyücünün ilk denemesinde ateş kitabın arkasında birkaç piksele düşüyordu. Yayıcı sol elin üstüne taşınıp alevin silueti genişletilince elde toplanma ve ileri çıkış birbirinden seçildi. Haydudun kaçışında kol ve omuz açılıyor, fakat 96 pikselde V3 ile V4 arasındaki hareket farkı saldırıdaki kadar belirgin değil. İnce kılıç, yüz ve kumaş kenarlarında açıya bağlı tek piksel sıçramaları hâlâ görülebiliyor. [Darbe kareleri](../examples/artistic/heavy-strike/sprites.png) · [Büyü katmanları](../examples/artistic/fire-release/passes.png) · [Kaçış siluetleri](../examples/artistic/dodge/silhouettes.png)

Her hareket dizininde dört karşılaştırma GIF’i ve şeffaf PNG sayfası vardır. 96 pikselde ayrıca son performans, yalnız VFX, siluetler ve katman dökümü bulunur. `passes.png` sütunları karakter, yerel ışık, iz, parçacık, birleşik efektler ve son görüntü sırasındadır. Büyülerde `lighting.png` çiftlerinin solunda yerel ve kenar ışığı kapalı, sağında açıktır.

## Ölçüm ve doğrulama

Aşağıdaki değerler CPU’da çekim başına 12 karenin ortalamasının 12 hareket üzerindeki medyanıdır (ms/kare). V4 ölçümünde dışa aktarılabilir görünür katmanlar da üretilir. İlk kare sahne derlemesini içerir. V3 çözücüsü 64 pikselden sonraki boyutlarda tekrar kullanılır, V4 kamera ve çözünürlüğe göre yeniden derlenir. Bu nedenle tablo uygulamanın bu kıyaslama yolundaki maliyetini gösterir. [Ham ölçümler](../examples/artistic/measurements.json)

| Piksel | V2 | V3 | V4 | VFX hazırlığı | İz ve parçacık çizimi | Yerel ışık | Piksel işlemi |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 4,72 | 14,91 | 29,11 | 0,01 | 0,33 | 0,11 | 0,95 |
| 96 | 6,38 | 7,01 | 27,94 | 0,01 | 0,36 | 0,15 | 1,04 |
| 128 | 7,99 | 8,98 | 29,72 | 0,01 | 0,36 | 0,18 | 1,08 |
| 256 | 23,80 | 26,31 | 52,34 | 0,02 | 0,40 | 0,48 | 1,33 |

Tepe süreç belleği 111 MiB oldu. Bu değer Python, arka uç, katmanlar ve kıyaslama görsellerini de içerir. Yerel kıyaslamada sağlayıcıya yapılan istek sayısı sıfırdır. Son kodla 1.728 V2/V3/V4 karakter karesi ikinci kez çizildi ve her biri kaydedilmiş PNG sayfasındaki karşılığıyla piksel piksel eşleşti. Yeniden üretmek için depo kökünde `python -m examples.benchmark_artistic` çalıştır.

Sanatsal yönetmen etkin bir sağlayıcıyla koreografi ve görsel yönlendirmeyi tek bir yapısal yanıtta ister. İsteğe bağlı eleştirmen, onaylı referansı, sıralı kareleri ve karakter siluetini, olay planını ve hareket tanısını alır. Bir faz vurgusunu, bir olayı veya sınırlı sayısal parametreleri değiştirebilir. Her iş için mevcut çağrı ve maliyet sınırları, görsel değerlendirme için 0–2 yineleme geçerlidir. Canlı OpenAI kalitesi değerlendirilmedi. Planlama, düzeltme ve çağrı sayısı denetimli sağlayıcı yanıtlarıyla test edildi. [Otomatik testler](../tests/test_artistic.py)

## Kalan sınırlar

- Ayak düzlemi, gövde açıklığı kestirimi ve poz seçimi tek karakter içindir. Siluet araması sınırlı sayıda aday kullanır. Her kamera açısında kusursuz el ve silah ayrımı garanti edilmez. Saç, zırh ve kapalı vizör küçük yüz ifadelerini örtebilir.
- İz ve parçacıkların karakterle örtüşmesi çözülür. Birbirini kesen farklı efektler çizim sırasını kullanır. Tam hacimsel saçılma, çevreden yansıyan ışık, dinamik ışıkların döktüğü geometrik gölgeler ve birbirinden bağımsız çoklu yönlü ışık düzenleme kapsam dışındadır.
- V4 parlaması ve sabitleme sınırlı renk basamaklarına dayanır. Karmaşık hareketlerde elle piksel düzeltmesi yararlı olabilir. PNG gerçek alfa ve renkleri korur, GIF önizlemesinin palet ve şeffaflık kısıtları vardır.
- Su, duman, buz ve rüzgâr için özel simülasyonlar, tam gövde ardıl görüntüleri, sürekli kumaş çarpışması ve kamera bazında elle anahtarlanmış şekil düzeltme editörü henüz yoktur. Serbest karışım modu ve ayrı ön/arka sahne sıralaması bu geçiş sözleşmesinin dışındadır.
- Editör sık kullanılan parametreleri gösterir. Özel renk rampaları, ivmeler, faz vurguları ve derinlik denetimli piksel düzeltmeleri yapısal plan üzerinden tanımlanır. Unity paketi dosya düzeyinde test edildi. Bu sürüm için Unity Editor’da oynatma ve bağımsız sanatçı değerlendirmesi yapılmadı.

PixelFX’in eylem fazları, basamaklı pozlama, tohumlu parçacıklar ve ışık birleştirmesi incelendi. Bu depodaki V4 denklemleri, efekt çizimleri, karakterler ve örnekler projede üretildi. PixelFX kodu, fontu veya görselleri dağıtıma alınmadı. [İncelenen PixelFX revizyonu](https://github.com/patch-gg/pixelfx/tree/5294518ce7c72e48b6100a744596e0acf57f2826) · [Lisans ve bildirimler](https://github.com/patch-gg/pixelfx/blob/5294518ce7c72e48b6100a744596e0acf57f2826/NOTICE.md)

### Silüet kalite ölçümleri

Art critic ayrıca karakterin alfa maskesinden boş kareleri, kenara temas eden kareleri, piksel alanının aralığını, komşu silüetlerin IoU değerini, merkez hareketini ve tekrarlanan maskeleri alır. Bunlar otomatik uyarılardır; kasıtlı beklemeleri veya perspektif değişikliklerini hata olarak sınıflandırmaz. VFX, ayrı karakter geçişi bulunduğunda ölçüm dışında kalır.

### Kamera ve piksel konturları

Anahtar pozlarda küçük el hedefi alternatifleri mevcut IK ile çözülen dirsek/el noktalarının izdüşümüne göre karşılaştırılır. Yüz ve diğer elden ayrışma, kolun okunabilirliği ve yönetmenin orijinal hedefine yakınlık birlikte değerlendirilir. Kontur işlemi yalnızca kaplı piksellerde, mevcut pigment rampalarıyla çalışır; derinlik ayrımı bulunan materyal sınırlarını ve dış silüeti vurgular. `outline=0` işlemi kapatır. Karakter tasarım yönlendirmesine de hedef çözünürlükte okunabilir büyük/orta/küçük biçimler ve katman ayrımı eklenmiştir.
