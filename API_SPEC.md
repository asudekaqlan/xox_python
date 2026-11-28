# XOX Backend Ortak API Sözleşmesi (Python & C++)

Bu doküman, **Frontend** geliştiren arkadaşın hem **Python backend** hem de **C++ backend** ile birebir aynı REST/JSON arayüzü üzerinden konuşabilmesi ve **Rapor** hazırlayan arkadaşın aynı metrikleri toplayabilmesi için hazırlanmıştır.

- Varsayılan Python Sunucu Adresi: `http://127.0.0.1:8000`
- CORS: Tüm originlere açık (`Access-Control-Allow-Origin: *`)
- Tahta koordinatları: `row` ve `col` değerleri `0`, `1`, `2` (3x3 matris)

---

## 1. Uç Noktalar (Endpoints)

### `GET /health`
Sunucunun ayakta olduğunu ve hangi dil/sürüm ile çalıştığını döner.

**Örnek Yanıt (`200 OK`):**
```json
{
  "status": "ok",
  "language": "python",
  "version": "3.14.7",
  "active_games": 1
}
```

---

### `POST /api/games`
Yeni bir oyun oturumu oluşturur.

**İstek Gövdesi (opsiyonel alanlar varsayılan değer alır):**
```json
{
  "mode": "pve",
  "human_mark": "X",
  "use_alpha_beta": false,
  "measure_memory": false,
  "auto_first_ai_move": true
}
```
- `mode`: `"pvp"` | `"pve"` (varsayılan `"pve"`)
- `human_mark`: `"X"` | `"O"` (`"O"` seçilirse ve `auto_first_ai_move: true` ise AI ilk `X` hamlesini otomatik oynar)
- `use_alpha_beta`: `bool` (varsayılan `false` -> saf Minimax)
- `measure_memory`: `bool` (varsayılan `false` -> `true` yapılırsa her AI hamlesinde `tracemalloc` bellek bilgisi de döner)

**Yanıt (`201 Created`):** `GameStateSnapshot` nesnesi:
```json
{
  "game_id": "a1b2c3d4e5f6",
  "mode": "pve",
  "status": "in_progress",
  "current_turn": "X",
  "board": [
    ["", "", ""],
    ["", "", ""],
    ["", "", ""]
  ],
  "winning_line": null,
  "move_count": 0,
  "move_history": [],
  "last_ai_metrics": null,
  "players": {
    "X": "human",
    "O": "ai"
  }
}
```

---

### `GET /api/games/{game_id}`
Mevcut oyunun durumunu döner (`200 OK`).

---

### `POST /api/games/{game_id}/move`
İnsan oyuncunun hamlesini işler. `pve` modunda `auto_ai: true` (varsayılan) ise AI cevabını da hemen hesaplayıp tek yanıtta döner.

**İstek Gövdesi:**
```json
{
  "row": 1,
  "col": 1,
  "auto_ai": true
}
```

**Yanıt (`200 OK`):** Güncel `GameStateSnapshot` (ör. `last_ai_metrics` dolu olarak):
```json
{
  "game_id": "a1b2c3d4e5f6",
  "mode": "pve",
  "status": "in_progress",
  "current_turn": "X",
  "board": [
    ["O", "", ""],
    ["", "X", ""],
    ["", "", ""]
  ],
  "winning_line": null,
  "move_count": 2,
  "move_history": [
    { "row": 1, "col": 1, "mark": "X" },
    { "row": 0, "col": 0, "mark": "O" }
  ],
  "last_ai_metrics": {
    "elapsed_ns": 12450000,
    "elapsed_ms": 12.45,
    "nodes_visited": 59705,
    "algorithm": "minimax",
    "used_alpha_beta": false,
    "current_memory_bytes": null,
    "peak_memory_bytes": null
  },
  "players": {
    "X": "human",
    "O": "ai"
  }
}
```

- `status` değerleri: `"in_progress"`, `"x_wins"`, `"o_wins"`, `"draw"`
- `winning_line`: Kazanan 3 hücrenin koordinat listesi, örn. `[[0, 0], [0, 1], [0, 2]]` veya `null`

---

### `POST /api/games/{game_id}/ai-move`
`auto_ai: false` kullanıldığında sıradaki AI hamlesini ayrı bir istek olarak tetikler (`200 OK`).

---

### `POST /api/games/{game_id}/reset`
Aynı oyun oturumunu sıfırlar (`200 OK`).

---

### `DELETE /api/games/{game_id}`
Oyun oturumunu bellekten siler (`200 OK`).

---

### `POST /api/benchmark`
Raporlama için boş tahtada Minimax performans ve bellek ölçümü çalıştırır.

**İstek Gövdesi:**
```json
{
  "iterations": 5,
  "use_alpha_beta": false,
  "measure_memory": true
}
```

**Yanıt (`200 OK`):**
```json
{
  "language": "python",
  "python_version": "3.14.7",
  "platform": "...",
  "iterations": 5,
  "use_alpha_beta": false,
  "nodes_visited_per_run": 549945,
  "total_elapsed_ms": 1450.12,
  "avg_elapsed_ms": 290.024,
  "min_elapsed_ms": 280.1,
  "max_elapsed_ms": 305.4,
  "median_elapsed_ms": 288.9,
  "peak_memory_bytes": 12345,
  "current_memory_bytes": 0,
  "board_shallow_bytes": 48
}
```
