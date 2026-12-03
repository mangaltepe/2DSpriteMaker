# V5 karakter tasarımı

V5’te karakterin kaynağı, parça geometrisini de taşıyan `character-dna/2` belgesidir. Örneğin Lumen Moth’un kanadının profilini değiştirmek için bir Python sınıfı eklemek gerekmez. Parçanın kesitleri düzenlendiğinde CPU çizicisi yeni kanadı dört yönden ve kayıtlı bir yürüyüşün her karesinde aynı kaynaktan çizer. [Örnek DNA](../examples/generative/lumen-moth.json) · [Yürüyüş](../examples/generative/walk.gif)

## Önceki mimarinin sınırları

| Alan | Önceki davranış | V5’teki karşılığı |
| --- | --- | --- |
| Tasarım | 2B Rig, kendi şekil ve kemik sözlüğünü kullanır. Image Engine, referanslardan görüntü üretir. Klasik volumetrik tanım üç gövde ailesi ve üç silah adı arasından seçer. | Volumetric içindeki Progressive V5 yolunda sağlayıcı, adlandırılmış parçaların katı geometrisini ve bağlanma biçimini yazar. |
| Model ve malzemeler | Klasik model gövde, saç ve kıyafeti Python üreticilerinde kurar. Malzeme adları sabittir. | Parçalar ve pigmentler tasarıma özgüdür. Sekiz üst katman, eski görünürlük ve dışa aktarım araçlarıyla ortak kalır. |
| Hareket | V2 temel iskelet, V3 insansı eklem rolleri ve IK, V4 ise aynı iskelet üzerinde poz ve sunum kullanır. | İnsansı tasarımlar bu rolleri eşleyebilir ve yeni dallar ekleyebilir. Özel statik iskeletler kendi köklerini tanımlar. |
| Saklama | Projede seçilen karakter ve her klibin kaynak kopyası tutulur. | Seçeneklerin her biri ayrıca kendi aşamasını, düzenleme geçmişini, bütçeli tasarım kaynağını ve önizlemelerini taşır. Eski DNA yüklenirken veri göçü gerekmez. |

## Bir tasarımın yaşam döngüsü

Art Director için bir yapılandırılmış istek beş düşük maliyetli taslak verir. Her taslakta tanınacak özellikler, kişilik, yaş sunumu, şekil dili, renkler, hedef çözünürlük ve silueti kuracak geometri bulunur. İnsansı temel isteğe bağlıdır. `scaffold: false` ile sağlayıcı ilk anatomiyi de kendisi tanımlayabilir. İlk dört görünümün uzun kenarı en fazla 64 pikseldir. Ön ve yan görünüm maskeleri birlikte karşılaştırılır. Örtüşme oranı 0,975’i aşan taslaklar reddedilir. Bu kontrol yalnızca birbirine çok benzeyen siluetleri yakalar.

| Kayıt | Üretilen veya değerlendirilen içerik |
| --- | --- |
| Foundation | Tasarım özeti, iskelet, birincil hacimler, tanınabilir siluet ve kil önizlemesi |
| Anatomy | Oranlar, duruş, ana anatomi ve ek eklemler |
| Wardrobe | Bedene bağlı, kendi hacmi olan kıyafetler |
| Equipment | Aksesuarlar, elde taşınan nesneler ve bağlantı noktaları |
| Face and hair | Yüz, saç, yaş ve ifade ayrıntıları |
| Surface details | Dikişler, kenarlar ve ana parçaya bağlı süslemeler |
| Materials | Palet basamakları, yüzey tepkisi ve tekrarlanan desenler |
| Native pixel review | Hedef ölçüde dört görünümden parça başına görünür piksel sayıları |
| Final review | Tarif, referans ve çizimden bir gözlem, gerekirse sınırlı düzeltme |

İş yalnızca seçili taslakta ilerler. Sağlayıcı ilgili parçaları, kilitli kimlikleri, dört görünümü, kil önizlemesini ve varsa kullanıcı referanslarını alır. Sonuç bir ekleme, değiştirme veya silme yamasıdır. Geçerli aşama SQLite’a kaydedildikten sonra sıradakine geçilir. Sağlayıcı hatası veya iptal sonrasında **Develop** ya da **Finish selected design** son başarılı aşamadan devam eder. Tek aşama için en fazla iki doğrulama düzeltmesi açılabilir. Her istek mevcut işin istek ve maliyet sınırına dahildir. Yeni başlatılan işin bütçesi ayrıdır. Her animasyon karesi yerelde çizilir.

Her tamamlanmış aşamanın son kaydı ve son 20 düzenleme saklanır. Düzenleme, sağlayıcı veya editör kaynağını ve değişen parça kimliklerini kaydeder. **Undo/Redo** son düzenlemeler arasında ilerler. **Restore stage** bir aşamanın kaynağı ve önizleme ölçülerini geri getirir. Kilitler bir parçayı, alt parçalarını ve konumunu belirleyen üst parçaları korur. Paylaşılan malzemeye dokunacak sıradan yamalar reddedilir. Tüm tasarıma ait bir geçmiş sürümünü açmak, o sürümün kilit durumunu da geri yükler. Animasyon için sabitlenen karakter ile daha önce kaydedilen klipler kendi kaynak kopyalarını korur. [İş akışı](../studio/volume/design/workflow.py) · [API ve proje kayıtları](../studio/app.py)

## Bir parçayı yazmak

Aşağıdaki bileşen **Inspect → Component geometry and material → Add as new component** ile yerel beş tasarımdan birine eklenebilir. Sol kol eklemi ve örnek tasarımların `brass` pigmentini kullanır. Kesit girdileri sırasıyla yükseklik, X ve Z yarıçapları, iki merkez kayması ve derece cinsinden burulmadır. Uzunluk birimi santimetredir. Y yukarı, pozitif Z öne doğrudur.

```json
{
  "id": "reed-epaulet",
  "attachment": "Larm",
  "layer": "armor",
  "material": "brass",
  "geometry": {
    "op": "loft",
    "profile": [[-1, -0.6], [0.6, -1], [1, 0.1], [0.2, 1], [-0.9, 0.5]],
    "rings": [[-9, 7, 6, -1, 0, 5], [-4, 11, 8, -2, 0, 12], [2, 8, 6, 0, 0, 0]]
  }
}
```

| İşlem | Geometri kuralları |
| --- | --- |
| `loft` | Farklı genişlik, merkez ve burulmaya sahip, yüksekliği artan kesitler. |
| `extrude` | Kapalı dışbükey profil, derinlik ve isteğe bağlı pah. |
| `revolve` | Yükseklik ve yarıçap dizisinden dönel yüzey, isteğe bağlı iç boşluk. |
| `bezier` | Dört kontrol noktası boyunca, başlangıç ve uç yarıçapları tanımlanmış süpürme. |
| `mesh` | Açık yüzeylere de izin veren indeksli üçgenler. İndeks, alan, kenar kullanımı ve sarım yönü denetlenir. |
| `compose` | Katıları döndürme, öteleme, ölçekleme, aynalama, tekrarlama ve bir kez üçgen altbölme. Birleştirilen parçalar kendi yüzlerini korur. |

Sağlayıcı çıktısı Pydantic modellerinden ve güvenilen geometri yorumlayıcısından geçer. Bileşik katılar başka bir bileşik katı çağıramaz. Bir karakter en fazla 120 parça ve 64 eklem içerir. Varsayılan sınırlar 10.000 köşe, 12.000 üçgen ve çizim geçişi başına 700.000 aday piksel örneğidir. Dağıtımda bu üç sınır düşürülebilir. Profil dışbükeyliği, sonlu koordinatlar, dönüşümün sayısal koşulu ve dönüşmüş yüz alanı doğrulanır. Örtüşen giysiler meşru olduğundan yüzeylerin birbirini kesmesi genel olarak yasaklanmaz. [Geometri işlemleri](../studio/volume/design/geometry.py) · [DNA şeması](../studio/volume/design/spec.py) · [Bütçe ayarları](../.env.example)

## Bağlantılar, desenler ve hareket

`parent` görünürlük, ayrıntı eşiği ve yerleşim için bileşen hiyerarşisini kurar. `attachment` bir ekleme veya adlandırılmış sokete bağlar. Yüzey işareti için `anchor` üst parçadaki üçgen indeksi ve toplamı bir olan üç barisentrik ağırlık alır. Çizici işareti hareket etmiş üçgen üzerinde konumlandırır. Ana parçanın topolojisini değiştiren düzenlemelerde işaretin üçgeni yeniden seçilmelidir. Bir `skin` bandı ikinci bir eklemle doğrusal geçiş verir. Sert parçalar bir eklemle taşınabilir. Ek kanat ve kuyruk eklemleri, seçilmiş başka bir eklemdeki yerel dönüşü sınırlı bir katsayı ile izleyebilir.

Pigmentte temel renk, renk basamakları, pürüzlülük, parlaklık ve emisyon vardır. İsteğe bağlı en fazla 16×16 ikili desen maskesi, seçilen nesne eksenleri, açı, aralık ve tohumla dinlenme pozundaki koordinatlarda örneklenir. Kameranın dönmesi motifi yüzeyde kaydırmaz. Parça ve desen bazında `minimum_pixels` küçük sprite’ta ince çizgiyi devreden çıkarır. Derinlik testi sonrasındaki parça görünürlüğü dört kameradan ölçülür. Göz gibi bir parça en fazla bir görünür piksele indiğinde inceleme bunu işaretleyebilir. Karakterin yüzünü izleyicinin tanıyıp tanımadığı ayrıca görsel değerlendirme gerektirir.

**Download character design** seçili aşamanın DNA’sını, dört şeffaf PNG görünümünü, portreyi, kil önizlemesini, tanı verilerini ve dinlenme pozunda GLB’yi içerir. İnsansı karakterler mevcut V3 ve V4 klipleriyle PNG, GIF, sprite sheet, Godot ve Unity paketlerinden yararlanır. GLB temel malzeme ve geometriyi taşır. Hareket, yüzey desenleri ve sinematik ışığın son görünümü PNG karelerindedir.

## Yerel örnekler ve gözlemler

`python -m examples.benchmark_design` beş karakterin DNA’sını, 40 aşamayı temsil eden tasarımları, yerel piksel ölçümlerini ve 12 karelik ortak yürüyüşü üretir. Ek API çağrısı yoktur. Aşağıdaki aralıklar beş karakterin aynı açıdan görüldüğü dinlenme karesinden alınmıştır.

| Karakter başına çözünürlük | Görünür parça sayısı | Karakterin kapladığı piksel |
| --- | ---: | ---: |
| 32×32 | 30–38 | 129–159 |
| 64×64 | 38–45 | 528–632 |
| 96×96 | 40–45 | 1.188–1.418 |
| 128×128 | 40–46 | 2.092–2.529 |
| 256×256 | 41–47 | 8.395–10.129 |

96 pikselde Reed Pilot’un yüksek, yana yatan şapkası, Meridian Reader’ın uzun cübbesi ve açık sakalı, Coral Herald’ın dallanan başlığı ayırt ediliyor. 32 pikselde yüz çizgileri ve göğüsteki motifler birkaç piksele iniyor. Bazı açılarda ince süsler gövdenin arkasında kalıyor. Beş yerel tasarımın ortak insansı gövdesi özellikle bacaklarda görülüyor. Kullanıcı tarifine göre sınırsız özgün karakter üretme kalitesi canlı sağlayıcıyla değerlendirilmedi. [Dört görünüm](../examples/generative/turnarounds.png) · [32 px](../examples/generative/native-32.png) · [96 px](../examples/generative/native-96.png) · [Ölçüm verisi](../examples/generative/coverage.json)

## Uygulamanın kapsamı

* Mock, elle hazırlanmış beş düzenlenebilir tasarım ailesi sunar. Serbest tariften özgün model kurma ve referans karşılaştırma, yapılandırılmış görsel girdi destekleyen sağlayıcı yolundadır. Entegrasyon denetimli yanıtlarla sınandı. Tek resimden doğru 3B rekonstrüksiyon ölçülmedi.
* Humanoid rolleri ve ek eklem sürücüleri V3/V4’e bağlanır. Tamamen özel iskeletler statik görünüm ve GLB olarak kullanılabilir. Çok bacaklı yürüyüş için otomatik IK zinciri keşfi ve özel lokomosyon hâlâ açıktır.
* Düzenleyici geometri ve desenleri JSON olarak açar. Etkileşimli köşe düzenleyici, yüz kas sistemi, genel spline yüzeyleri ve Boolean katı işlemleri kapsam dışındadır. Barisentrik bağlantılar, üçgenlerin anlamsal kimliğini topoloji değişiminde otomatik aktarmaz.
* Stil özeti serbest metin kabul eder. Çizicide altı mevcut profil vardır. Her profil gömlek manşetini, etek genişliğini, yaka yüksekliğini ve bağlantı ayrıntılarını yönlendirir. Sağlayıcı, taslakta `blueprint.cut` alanıyla kendi kesimini tanımlayabilir. Değerler DNA’ya ve üretilen geometriye kaydedilir. Tam bir özel gölgelendirici dili bulunmaz.
* Aşama çıktıları proje içinde saklanır. Yeniden kullanma ve devam etme aynı proje içindir. Projeler arası sağlayıcı yanıt önbelleği veya bütün geçmişi koruyan sınırsız bir sürüm deposu uygulanmadı.
