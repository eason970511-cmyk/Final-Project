# 週末返鄉不斷線：宿舍除濕集水箱滿水與防霉預警系統 (D1515392)

這是一套使用 ESP32、MQTT 與 Node-RED 製作的宿舍環境與水位監測系統，可即時量測溫濕度與水面距離並換算水位百分比，搭配現場 RGB LED 燈號告警與網頁儀表板遠端控制。

---

## 1. 解決的情境（使用者故事）

我平常住在台中租屋處，每週五下午到週一中午固定會回台南，連續約 72 小時沒有人在房間。每次遇到連續下雨時，除濕機集水箱幾乎不到一天就滿了，接著便自動斷電無法繼續運作。雖然可以在週五回家前先倒水，但這種作法沒辦法即時掌握房間現況，有時甚至會聞到發霉的味道，缺乏提前預警與遠端監測的能力；即使房內有裝監視器，也無法得知水箱剩餘容量與濕度變化。

| 項目 | 傳統作法 | 我的這個系統 |
| :--- | :--- | :--- |
| **濕度監測** | 無法遠端感知，只能等下次回去後肉眼查看。 | DHT11 即時讀取資料，透過 MQTT 傳送到雲端與儀表板。 |
| **水箱滿水偵測** | 依賴機器被動斷電，無法得知何時滿水跟剩餘容量。 | 超音波連續測距，換算滿水百分比呈現。 |
| **告警與互動** | 無通訊與連線能力，滿水異常無法發送通知。 | 開發板上有 RGB LED 變色告警，Dashboard 支援遠端控制。 |

---

## 2. 硬體清單（Bill of Materials）與接線表

| 元件（型號／數量） | 元件腳位 | ESP32 腳位 | 電壓 | 備註 |
| :--- | :--- | :--- | :--- | :--- |
| **ESP32 DevKit V1** (×1) | 主控板 | — | 5V 供電 / 3.3V 邏輯 | Micro-USB 供電，內建 2.4GHz Wi-Fi |
| **DHT11 溫濕度模組** (×1) | DATA / VCC / GND | GPIO 4 / 3V3 / GND | 3.3V | 讀取溫濕度（濕度 > 70.0% 警報），讀取失敗回傳 `None` |
| **HC-SR04 超音波模組** (×1) | Trig / Echo / VCC / GND | GPIO 5 / GPIO 18 / VIN / GND | 5V | 預設桶深 25.0 cm、滿水距離 8.0 cm；建議 Echo 補 1k/2kΩ 分壓降至 3.3V |
| **4 腳共陰極 RGB LED** (×1) | R / G / 最長腳 (GND) | GPIO 2 / GPIO 15 / GND | 3.3V | R、G 腳位都要串聯 220Ω 限流電阻；綠燈正常、紅燈警報、黃燈代表警報解除 |
| **220Ω 電阻** (×2) | 串聯 R / G 迴路 | — | — | 限流保護，避免 LED 與板端 GPIO 燒掉 |
| **830 孔麵包板 (×1) + 杜邦線** | 電源軌 3V3 / VIN / GND | — | — | 免焊接建立共地與電源軌 |
| **L 型固定支架**（紙板／壓克力） | 水箱邊緣固定 | — | — | 超音波垂直朝水面，DHT11 避開水氣直噴 |

---

## 3. 系統架構圖與裝置爆炸圖

### 系統資料流與網路通訊架構圖
![系統架構圖](docs/system_architecture.png)

### 裝置設備爆炸圖
![裝置爆炸圖](docs/exploded_view.png)

### 實體接線與測試照片
![實體接線圖](docs/wiring_photo.jpg)

---

## 4. MQTT Topic 規劃表

* **Broker：** `mqtt.clearsky.idv.tw`
* **Port：** `1883`
* **QoS：** `0`（實際驗證版本兩端皆統一設為 QoS `0`）

| Topic 名稱 | 方向 | Payload 範例 | QoS | Retain | 用途說明 |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `D1515392/aita/esp32/data` | ESP32 → Broker → Node-RED / PC | `{"sid":"D1515392","temperature":25,"humidity":49,"distance":10.1,"water_level":87.6,"alert":false,"silenced":false,"status":"OK"}` | 0 | 否 | 每 5 秒上報溫濕度、距離、水位與告警狀態 |
| `D1515392/aita/esp32/cmd` | Dashboard → Broker → ESP32 | `auto` / `silence` / `test_red` / `test_green` | 0 | 否 | 遠端控制：恢復自動、靜音、測試紅燈、測試綠燈 |

> **備註：** 系統設計規劃中亦包含 `status`（LWT 離線遺囑）主題；目前實際上傳與 Node-RED 測試完成的程式已統一使用上述 `D1515392/aita/esp32/data` 與 `D1515392/aita/esp32/cmd`（QoS 均為 `0`），確保 ESP32 與 Dashboard 兩端通訊一致。

---

## 5. 安裝與執行步驟

### 步驟 1：安裝並執行電腦端 Python 程式
在專案根目錄開啟終端機，使用 `uv` 同步環境並啟動：

```bash
uv sync
uv run src/main.py

```

## 6. 已知問題與未來工作

### 開發過程中遇到的問題與解決過程

#### 一、ESP32 端（MicroPython、Wi-Fi 跟感測器）
* **Wi-Fi 重連時出現 `OSError: Wifi Internal State Error`**
  * **問題：** 程式重新執行或重連 Wi-Fi 時，Thonny Shell 跳出 `OSError: Wifi Internal State Error`，導致網路與 MQTT 無法啟動。
  * **原因：** ESP32 的網路介面處在啟動或半連線狀態，程式沒有先關閉重置就直接呼叫連線。
  * **解決：** 在 `connect_wifi()` 加入介面重置流程：先呼叫 `wlan.active(False)` 然後 `time.sleep(0.5)`，再 `wlan.active(True)` 停頓 0.5 秒後才執行 `wlan.connect()`，搭配 `try/except` 捕捉例外並設定逾時迴圈避免卡死。
* **MQTT 連線被 Broker 拒絕，跳出 `MQTT 連線失敗: 5`**
  * **問題：** Thonny Shell 一直印出 `MQTT 連線失敗: 5`，等待 10 秒重試。
  * **原因：** MQTT 錯誤碼 `5` 代表未授權。原本的 `main.py` 從外部檔案 `wifi_config.py` 讀取 `MQTT_USER` 與 `MQTT_PASSWORD`，但板子沒有這個檔案或帳密，所以 ESP32 沒帶帳密去連 `mqtt.clearsky.idv.tw`。
  * **解決：** 先用測試程式驗證帳密可正常連線，再移除 `wifi_config.py`，直接把確定能連的 Wi-Fi 帳密（`WIFI_SSID` / `WIFI_PASSWORD`）、MQTT 帳密（`MQTT_USER` / `MQTT_PASSWORD`）與學號 `CLIENT_ID = b"D1515392"` 寫入 `main.py`，重新上傳後才成功連上。
* **Thonny 有亂碼與未覆蓋板子 `main.py`**
  * **問題：** 終端機偶爾出現亂碼（USB 序列埠掉字元），在電腦修改完 `main.py` 後，ESP32 重啟一樣會印出舊的 Topic。
  * **原因：** 在 Thonny 按綠色執行按鈕只是執行電腦端程式，沒有真正覆蓋掉 ESP32 內部原本的 `main.py`。
  * **解決：** 使用 Thonny 的 `Upload to /` 上傳（或另存新檔到開發板裡面直接覆蓋 `main.py`），再按板子的 `EN / RST` 重啟鍵，確認 Shell 穩定印出新版主題與連線成功。
* **開機重啟會顯示 DHT11 讀取失敗**
  * **問題：** 重啟時出現 `DHT11 讀取失敗`，溫度與濕度欄位輸出 `null`。
  * **原因：** 板子剛開機或重啟瞬間，DHT11 感測器還沒穩定，第 1 筆讀取常會觸發例外回傳 `null`。
  * **解決：** 在 `read_dht11()` 裡面用 `try/except` 捕捉錯誤並回傳 `(None, None)`，避免整支程式當機；在第 2、第 3 筆就會恢復正常，同時在 Node-RED 端加上防呆，避免儀表板出現錯誤。
* **超音波距離超過預設桶深（水位負數風險）**
  * **問題：** 實際測試時 HC-SR04 測得距離是 38 cm，大於程式預設的桶深 `TANK_DEPTH = 25.0 cm`。
  * **原因：** 如果直接套用百分比公式，會算出負值水位，Gauge 指針與折線圖會顯示異常。
  * **解決：** 在 `calc_water_pct()` 加入上下限保護（`< 0.0` 設為 `0.0`、`> 100.0` 設為 `100.0`），讓畫面穩定顯示 `0.0%` 無負數。

#### 二、MQTT 連線
* **ESP32 與 Node-RED 的 Topic 與 QoS 不一致**
  * **問題：** Node-RED 畫面顯示已連接，但按「測紅燈」按鈕後，Thonny Shell 沒有印出收到指令 `test_red`，而且 `debug 1` 完全空白沒有訊息。
  * **原因：** 靜音、恢復自動、測綠燈按鈕原本填 `fcu115iot/D1515392/cmd`，但測紅燈與 `mqtt out (cmd)` 節點填成 `D1515392/aita/esp32/cmd`（`mqtt out` 只要本身有填 Topic 就會覆蓋按鈕送出的 Topic）；加上 `main.py` 訂閱 `cmd` 用 `qos=0`，Node-RED 的 `mqtt out` 卻設為 `qos="1"`。
  * **解決：** 逐一比對兩端設定，把所有 Topic 統一改為 `D1515392/aita/esp32/data` 與 `D1515392/aita/esp32/cmd`，QoS 全部統一設為 `0`。

#### 三、Node-RED 與 Dashboard 儀表板端
* **重複匯入導致兩個「流程 1」分頁與空殼群組衝突**
  * **問題：** `/ui` 儀表板畫面異常、元件重複或圖沒跑。
  * **原因：** `flows.json` 中同時存在舊的流程與新匯入的流程，兩套溫濕度儀表板都塞進同一個 `MQTT_Test` 群組；另外也多出一個未使用的空白群組。
  * **解決：** 刪除舊分頁與未使用的 `ui_group`，整理成單一分頁「D1515392 宿舍監測」，並將 `MQTT_Test` 與「水位與控制」重新編號。
* **`water_function` 接線錯誤，把文字訊息送到折線圖**
  * **問題：** `water_chart` 折線圖沒辦法正常繪圖。
  * **原因：** `water_function` 下方輸出同時連到了 `distance_text` 與 `water_chart`，造成折線圖收到非數字字串無法繪製。
  * **解決：** 把 `water_function` 上方輸出接 `water_level` 與 `water_chart`，下方輸出只連接 `distance_text`。
* **`mqtt in` 與 JSON 節點重複互轉**
  * **問題：** 欄位對不上時出現 `NaN`、`undefined` 或 `SyntaxError` / JSON 解析錯誤。
  * **原因：** `mqtt in` 設為 `auto-detect` 會自動轉成物件，後面又接了切換模式的 JSON 節點把物件轉回字串，最後在 function 裡又寫 `JSON.parse(msg.payload)`。
  * **解決：** 將 `mqtt in` 的輸出改為解析後的 JSON 物件（`json`），移除多餘的 JSON 轉換節點；在 4 個 function 中統一鍵名、補上 `try/catch` 安全解析與 `typeof === "number" && !isNaN(...)` 檢查。
* **折線圖時間過短與濕度範圍設定不好**
  * **問題：** ESP32 暫停超過 3 分鐘後，折線圖被清空看起來像沒在跑。
  * **原因：** 3 張折線圖僅設 3 分鐘，`humidity_chart` 開啟了 `legend: true` 卻未提供 `msg.topic`。
  * **解決：** 把 3 張折線圖保留時間拉長到 30 分鐘，統一關閉單線圖例（`legend: "false"`）並在 function 中補上 `msg.topic`，將濕度儀表板與折線圖最小值由 30 改成 0。

#### 四、繳交
* **壓縮檔格式不對**
  * **問題：** 使用 7-Zip 壓縮時預設產出 `.7z` 檔，與規定繳交的 `.zip` 格式不符。
  * **解決：** 將封存格式切換為 `.zip`，並確認壓縮檔內包含可執行的 `main.py` 與從 Node-RED 匯出的 `flows.json`。

---

### 7. 未來工作（AI 建議的發展方向）
* **串接手機主動推播：** 未來預計串接 **LINE Messaging API** 或 **Telegram Bot**，實現手機高濕度與滿水主動推播（因需額外申請權杖與雲端固定伺服器部署，期末先以 Dashboard 為主）。
* **硬體外殼與保護升級：** 以 **3D 列印製作專用防潑水外殼**（目前先以 L 型支架驗證機構穩定度），並為 **HC-SR04 Echo 腳位補齊 `1k/2kΩ` 實體分壓電阻**，保護板端 GPIO。
* **感測器升級與跨寢室擴充：** 升級為更高精度的 **DHT22** 感測器，並利用 **MQTT 萬用字元（`#`）** 實現整棟宿舍跨寢室連網監控。

---

## 8. 參考資料與 AI 使用聲明

### 參考資料
1. 115-1 基礎程式設計（一）課程講義與期末專題規範（`Final_project.pdf`）。
2. MicroPython 官方文件（`dht`、`machine.time_pulse_us`、`umqtt.simple`）。
3. Paho MQTT Python 文件、Node-RED Dashboard 官方說明庫。

### AI 使用聲明
* **使用工具：** Google Gemini
* **AI 協助項目：** 這個專題的系統架構、硬體接線、ESP32 程式、Node-RED 畫面跟測試，都是由我獨立完成。開發的時候遇到跳出看不懂的錯誤訊息（例如 Wi-Fi 連不上、MQTT 帳號密碼被擋掉，或是資料格式錯掉變亂碼）時，我會貼給 AI 幫我找出可能哪裡寫錯；另外像不太懂的程式寫法（斷線自動重連、怎麼防止感測器讀失敗當機）、感測器（溫濕度、超音波、RGB 燈）腳位接線確認，以及怎麼避免距離太大算出負水位的概念，我都是確認大致懂了之後，再自己修改進程式裡。[cite: 23, 34, 35, 36, 37, 38, 39]