# XOX (Tic-Tac-Toe) — Python OOP Backend

Nesne Yönelimli Programlama (OOP) dersi projesi kapsamında **Python** ve **C++** dillerini performans, bellek kullanımı, çalışma süresi ve kod yapısı açısından karşılaştırmak amacıyla geliştirilmiş saf standart kütüphane tabanlı XOX backend uygulamasıdır.

## Mimari ve OOP İlkeleri

Proje, C++ karşılığıyla doğrudan eşleştirilebilecek şekilde modüler OOP sınıflarına ayrılmıştır:

| Modül | Sınıflar | OOP İlkesi |
| :--- | :--- | :--- |
| `xox_backend/models.py` | `Mark`, `GameStatus`, `GameMode`, `Move`, `MoveMetrics`, `GameStateSnapshot` | Soyutlama, değişmez değer nesneleri (`frozen=True` dataclasses, `Enum`) |
| `xox_backend/board.py` | `Board` | Kapsülleme (`_grid`, `_move_count`, `@property`), durum doğrulama |
| `xox_backend/minimax.py` | `SearchStrategy` (ABC), `MinimaxStrategy` | Strateji Tasarım Deseni, Soyutlama, Polimorfizm |
| `xox_backend/player.py` | `Player` (ABC), `HumanPlayer`, `AIPlayer` | Kalıtım (Inheritance) ve Polimorfizm (`choose_move`) |
| `xox_backend/game.py` | `Game`, `GameManager` | Bileşim (Composition), oturum ve tur yönetimi |
| `xox_backend/metrics.py` | `PerformanceMeasurer`, `BenchmarkResult` | Süre (`perf_counter_ns`) ve bellek (`tracemalloc`, `sys.getsizeof`) ölçümü |
| `xox_backend/server.py` | `XOXHTTPServer`, `XOXRequestHandler` | Harici bağımlılıksız REST/JSON API katmanı |

> **Adil Ölçüm Notu:** `PerformanceMeasurer.measure_search`, `tracemalloc` aktifken oluşacak izleme yükünün çalışma süresini bozmaması için önce saf süreyi `time.perf_counter_ns()` ile ölçer, bellek ölçümü istenirse ayrı bir geçişte `tracemalloc` çalıştırır.

## Gereksinimler

- Python 3.11+ (yalnızca Python standart kütüphanesi kullanır, `pip install` gerekmez).

## Kullanım

### 1. HTTP/JSON API Sunucusunu Başlatma (Frontend Bağlantısı İçin)

```bash
python main.py serve --host 127.0.0.1 --port 8000
```

Tüm uç noktalar ve örnek JSON şemaları için [API_SPEC.md](API_SPEC.md) dosyasına bakın.

### 2. Doğrudan Python Sınıfı Olarak Kullanma (Python Frontend İçin)

```python
from xox_backend import Game, GameMode, Mark

game = Game(mode=GameMode.PVE, human_mark=Mark.X, use_alpha_beta=False, measure_memory=True)
snapshot = game.play_human_turn_and_respond(1, 1)
print(snapshot.board)
print(snapshot.last_ai_metrics)
```

### 3. Terminal Üzerinden Oynama

```bash
python main.py play --mode pve --mark X
```

### 4. Performans ve Bellek Benchmark'ı (Rapor İçin)

```bash
python main.py benchmark --iterations 5 --compare-alpha-beta
python main.py benchmark --iterations 5 --compare-alpha-beta --json
```

### 5. Birim ve Entegrasyon Testlerini Çalıştırma

```bash
python -m unittest discover -s tests -v
```
