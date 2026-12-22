115-1_FinalProject_D1515392_陳品任
# IoT 宿舍環境與水位監測系統 (D1515392)

這個專題是用 ESP32 和 Node-RED 做的一套宿舍環境與水位監測系統。大概成三個部分：ESP32 負責測量溫濕度跟水位、控制現場的燈號，中間透過 Wi-Fi 連到 MQTT （`mqtt.clearsky.idv.tw`，Port是 `1883`，兩邊都用 QoS `0`）來傳資料，感測數值會送到 `D1515392/aita/esp32/data`，控制指令則從 `D1515392/aita/esp32/cmd` 收到；最後由 Node-RED 把數字畫成儀表板跟折線圖，也會顯示距離和燈號狀態，也有遠端控制按鈕。

硬體接線的部分，**DHT11 溫濕度感測器**接到 ESP32 的 `GPIO 4`，用來量溫度跟濕度（濕度如果超超過 `70.0%` 就會警報）；**HC-SR04 超音波感測器**的 `Trig` 接 `GPIO 5`、`Echo` 接 `GPIO 18`，量水面距離，再用預設桶深 `25.0 cm` 和滿水距離 `8.0 cm` 換算成水位百分比；**RGB LED 指示燈**是紅接 `GPIO 2`、綠接 `GPIO 15`，綠燈代表正常、紅燈代表警報，紅綠一起亮的時候黃燈代表警報已經沒有。

主要的程式在 `esp32/main.py`。裡面除了每 5 秒定時把數據跟狀態送出之外，也做了幾層防呆：Wi-Fi 或 MQTT 斷線會自己重新接（重連 Wi-Fi 前會先重置介面，避免出現 `OSError: Wifi Internal State Error`）；DHT11 讀失敗會回傳 `null` 才不會讓整個程式當掉；HC-SR04 有設定等待上限，沒收到也不會卡死；算出水位百分比時也會把數字鎖在 `0%` 到 `100%` 之間，避免出現負數。每輪迴圈都會用 `client.check_msg()` 檢查有沒有收到網頁按下的指令（`auto` 恢復自動、`silence` 靜音、`test_red` 測紅燈、`test_green` 測綠燈）。Node-RED 那邊（`node-red/flow.json`）是直接把收到的資料轉成 JSON，再用 4 個 `function` 節點分別處理溫度、濕度、水位與距離，還有狀態文字。

資夾裡有放架構圖跟爆炸圖、ESP32 程式、Node-RED 流程檔、簡報跟展示影片。要跑起來的話，先把 `node-red/flow.json` 匯入 Node-RED，確認 `MQTT Test` 裡面的帳號密碼沒錯，按 Deploy 再打開 `http://localhost:1880/ui`；接著用 Thonny 把 `esp32/main.py` 裡的 Wi-Fi 跟 MQTT 帳密填好，上傳覆蓋到板子根目錄並重開機，就可以開始駛用。