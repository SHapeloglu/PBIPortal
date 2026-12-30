<img src="assets/icon.svg" width="64" height="64" alt="">

# PowerBI — pbikit

Power BI `.pbix` modellerini **incelemek, belgelemek, denetlemek ve Git'te karşılaştırmak** için bir Python aracı.

`.pbix` dosyası bir ZIP arşividir ve Git'te anlamlı bir diff vermez. `pbikit` modeli (tablolar, kolonlar, measure'lar, ilişkiler, Power Query sorguları) düz bir JSON anlık görüntüye çevirir; böylece değişiklikler satır satır izlenebilir.

## Özellikler

| Komut | Ne yapar |
|---|---|
| `pbikit inspect` | Model özetini ekrana yazar |
| `pbikit docs` | Markdown model belgesi üretir (measure'lar, ilişkiler, sorgular, bulgular) |
| `pbikit lint` | Denetim kurallarını çalıştırır; CI için çıkış kodu verir |
| `pbikit snapshot` | Modeli Git dostu, kararlı sıralı JSON'a çevirir |
| `pbikit diff` | İki JSON anlık görüntüsü arasındaki farkı (`+`, `-`, `~`) gösterir |
| `pbikit measures` | Measure listesini TSV olarak üretir (Excel / Google Sheets'e yapıştırılabilir) |
| `pbikit-mcp` | Aynı işlevleri bir **MCP sunucusu** olarak açar; Claude gibi istemciler modeli araç olarak inceler |

Denetim kuralları:

- **Hata:** boş measure ifadesi; Power Query içinde şifre/token benzeri alan
- **Uyarı:** çok-çok (M:M) ilişki; çift yönlü filtre; sabit sunucu adresi (localhost / IP)
- **Bilgi:** açıklamasız measure; klasörsüz measure; pasif ilişki; varsayılan tablo adı (`Sheet1`, `Sorgu1`); hiçbir yere bağlı olmayan tablo

Şifreler hiçbir çıktıda gösterilmez: belgede `Password=***` olarak maskelenir, denetimde yalnızca anahtar adı (`password`) raporlanır.

## Kurulum

Python 3.11 ile test edildi. (Python 3.15'te `pbixray`'nin `xpress9` bağımlılığı derlenemedi.)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\activate
pip install -e ".[dev]"
```

> **Not:** Bazı makinelerde NumPy'nin OpenBLAS'ı `Memory allocation ... giving up` hatası verebilir. Bu durumda `set OPENBLAS_NUM_THREADS=1` ile çalıştırın.

## Kullanım

```powershell
# Model özeti
pbikit inspect rapor.pbix

# Belge üret (.pbix veya .json girdisi)
pbikit docs rapor.pbix -o docs/rapor.md

# Denetim: hata varsa 1 ile çıkar (varsayılan)
pbikit lint rapor.pbix
pbikit lint rapor.pbix --fail-on warning      # uyarı da hata sayılsın
pbikit lint rapor.pbix --json                 # makine okunabilir çıktı

# Git için anlık görüntü
pbikit snapshot rapor.pbix -o model/rapor.json

# Değişiklikleri gör
pbikit diff eski/rapor.json model/rapor.json

# Measure listesi (Excel'e yapıştırılabilir TSV)
pbikit measures rapor.pbix -o docs/measures.tsv

# Power BI Project (PBIP) klasöründen doğrudan (TMDL, .pbix gerekmez)
pbikit inspect proje/Satis.SemanticModel
pbikit lint proje/Satis.pbip
```

Girdi olarak şunlar kabul edilir:

| Girdi | Okuyucu | Not |
|---|---|---|
| `.pbix` | pbixray | Format dizesi (`FormatString`) bu kaynaktan alınamaz; TSV'de boş kalır |
| `.json` | snapshot okuyucu | `pbikit snapshot` çıktısı; Git'te saklanır |
| `*.SemanticModel` / `definition` klasörü / `.pbip` | TMDL okuyucu | Fabric ve PBIP dışa aktarımları; düz metin, pbixray gerekmez |

TMDL okuyucusu, Microsoft TMDL sözdizimini kapsar: tablo, kolon, measure (çok satırlı ``` blokları dahil), `///` açıklamaları, ilişkiler ve M partition kaynakları. Rol, kültür, perspektif ve hiyerarşiler şimdilik yok sayılır.

## MCP ile kullanım

Claude Code veya başka bir MCP istemcisi, modeli `pbikit-mcp` üzerinden araç olarak inceleyebilir:

| Araç | Ne döndürür |
|---|---|
| `inspect_model` | Model özeti |
| `lint_model` | Denetim bulguları (JSON) |
| `document_model` | Markdown model belgesi |
| `list_measures` | Measure listesi (TSV) |
| `diff_models` | İki model arasındaki farklar |

Kurulum ve istemci yapılandırması (proje kökünde `.mcp.json`):

```json
{
  "mcpServers": {
    "pbikit": {
      "command": "<repo>\\.venv\\Scripts\\pbikit-mcp.exe"
    }
  }
}
```

Araçlar yalnızca okur ve verilen yolu açar; çalıştığı kullanıcının erişebildiği her dosyaya ulaşabilir. Bu yüzden yalnızca kendi makinenizde ve güvendiğiniz istemcilerle kullanın.

## Git iş akışı

1. `.pbix` dosyasını değiştirdikten sonra anlık görüntüyü yeniden üretin:
   `pbikit snapshot rapor.pbix -o model/rapor.json`
2. `model/rapor.json` ve `docs/rapor.md` dosyalarını commit edin. `.pbix` dosyası `.gitignore` ile dışarıda tutulur.
3. Pull request'te `model/rapor.json` farkına bakarak measure ve ilişki değişikliklerini gözden geçirin.

Anlık görüntü dosyaları `.pbix` olmadan da çalışır: `inspect`, `docs` ve `lint` komutları `.json` girdi kabul eder. CI'da şöyle kullanılabilir:

```yaml
- run: pbikit lint model/rapor.json --fail-on error
```

## Gizlilik

- Anlık görüntü ve belgeler tablo/sunucu adları ve Power Query metinleri içerir. Repoyu **özel** tutun ve commit etmeden önce gözden geçirin.
- Gizli değerler (şifre, token) `snapshot` ve `docs` çıktılarına girmez; `lint` yalnızca sorguda bulunan alan adlarını bildirir.
- `.pbix` dosyaları veri içerebileceği için `.gitignore` ile repo dışında tutulur.

## Geliştirme

```powershell
pytest                                           # birim testleri
$env:PBIKIT_SAMPLE = "C:\yol\rapor.pbix"; pytest  # gerçek dosyayla uçtan uca test
```

Proje yapısı:

```text
src/pbikit/
  model.py      pbixray'den bağımsız veri yapıları ve JSON biçimi
  reader.py     girdi yönlendirme; .pbix okuma (pbixray burada yüklenir)
  tmdl.py       TMDL / PBIP okuyucusu (düz metin, pbixray gerektirmez)
  security.py   gizli değer tespiti ve maskeleme
  lint.py       denetim kuralları (yeni kural: @_rule ile fonksiyon ekleyin)
  docs.py       Markdown belge üretimi
  diffing.py    anlık görüntü karşılaştırma
  tsv.py        measure TSV dışa aktarımı
  summary.py    model özeti (CLI ve MCP ortak)
  mcp_server.py MCP sunucusu (pbikit-mcp)
  cli.py        komut satırı arayüzü
tests/          birim testleri; TMDL örneği tests/fixtures altında (kişisel veri içermez)
```

## Yol haritası

- Measure ifadelerinde kullanılmayan tablo/kolon tespiti
- TMDL'de rol, kültür ve perspektif desteği
- PBI Report Server / SSRS dışa aktarımıyla (`ssrs-reportserver-export`) birleştirme
- Canlı modelden DAX INFO sorgularıyla okuma (`pbi-docs` yaklaşımı)
- MCP sunucusuna DAX çalıştırma (yalnızca açık onayla ve salt okunur sorgular)
