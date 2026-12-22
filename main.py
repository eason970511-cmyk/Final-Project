import dht
import time
import network
import ujson
from machine import Pin, time_pulse_us
from umqtt.simple import MQTTClient

STUDENT_ID = "D1515392"
WIFI_SSID = "Eason"
WIFI_PASSWORD = "12345678910"

MQTT_BROKER = "mqtt.clearsky.idv.tw"
MQTT_PORT = 1883
MQTT_USER = "aita"
MQTT_PASSWORD = "AITAb109"
CLIENT_ID = STUDENT_ID.encode() 

TOPIC_DATA = b"D1515392/aita/esp32/data"
TOPIC_CMD = b"D1515392/aita/esp32/cmd"

TANK_DEPTH = 25.0
FULL_DIST = 8.0
HUM_LIMIT = 70.0
INTERVAL_SEC = 5

dht_sensor = dht.DHT11(Pin(4))
trig = Pin(5, Pin.OUT)
echo = Pin(18, Pin.IN)
led_red = Pin(2, Pin.OUT)
led_green = Pin(15, Pin.OUT)

wlan = network.WLAN(network.STA_IF)
client = None
mqtt_connected = False
mode = "auto" 


def on_msg(topic, msg):
  global mode
  try:
    text = msg.decode("utf-8").strip().lower()
  except Exception:
    return

  if text in ("silence", "mute", "1"):
    mode = "silence"
  elif text in ("auto", "reset", "unmute", "0"):
    mode = "auto"
  elif text == "test_red":
    mode = "test_red"
  elif text == "test_green":
    mode = "test_green"
  print("收到指令:", text, "| 目前模式:", mode)


def connect_wifi():
  try:
    if wlan.isconnected():
      wlan.disconnect()
  except Exception:
    pass
  wlan.active(False)
  time.sleep(0.5)
  wlan.active(True)
  time.sleep(0.5)
  wlan.connect(WIFI_SSID, WIFI_PASSWORD)
  for _ in range(20):
    if wlan.isconnected():
      break
    time.sleep(1)
  if wlan.isconnected():
    print("Wi-Fi 已連線:", wlan.ifconfig()[0])
    return True
  print("Wi-Fi 連線失敗")
  return False


def connect_mqtt():
  c = MQTTClient(
      CLIENT_ID,
      MQTT_BROKER,
      port=MQTT_PORT,
      user=MQTT_USER,
      password=MQTT_PASSWORD,
      keepalive=60,
  )
  c.set_callback(on_msg)
  c.connect()
  c.subscribe(TOPIC_CMD, qos=0)
  print("MQTT 已連線並訂閱:", TOPIC_CMD)
  return c


def read_dht11():
  try:
    dht_sensor.measure()
    return dht_sensor.temperature(), dht_sensor.humidity()
  except Exception:
    print("DHT11 讀取失敗")
    return None, None


def read_distance():
  try:
    trig.value(0)
    time.sleep_us(2)
    trig.value(1)
    time.sleep_us(10)
    trig.value(0)
    t = time_pulse_us(echo, 1, 30000)
    if t > 0:
      return round((t * 0.0343) / 2.0, 1)
  except Exception:
    print("HC-SR04 讀取失敗")
  return None


def calc_water_pct(distance):
  if distance is None or distance < 0:
    return None
  pct = (TANK_DEPTH - distance) / (TANK_DEPTH - FULL_DIST) * 100.0
  if pct < 0.0:
    pct = 0.0
  if pct > 100.0:
    pct = 100.0
  return round(pct, 1)


def update_led(alert, current_mode):
  if current_mode == "test_red":
    led_red.value(1)
    led_green.value(0)
    return "測試模式（紅燈）"
  if current_mode == "test_green":
    led_red.value(0)
    led_green.value(1)
    return "測試模式（綠燈）"
  if alert and current_mode == "silence":
    led_red.value(1)
    led_green.value(1)
    return "告警已靜音（黃燈）"
  if alert:
    led_red.value(1)
    led_green.value(0)
    return "告警中（紅燈）"
  led_red.value(0)
  led_green.value(1)
  return "正常（綠燈）"

led_red.value(1)
led_green.value(0)
time.sleep(0.5)
led_red.value(0)
led_green.value(1)
time.sleep(0.5)

while True:
  if not wlan.isconnected():
    mqtt_connected = False
    connect_wifi()

  if wlan.isconnected() and not mqtt_connected:
    try:
      client = connect_mqtt()
      mqtt_connected = True
    except Exception as err:
      mqtt_connected = False
      print("MQTT 連線失敗:", err)
      time.sleep(3)
      continue

  if mqtt_connected and client is not None:
    try:
      client.check_msg()
    except Exception as err:
      print("MQTT 收訊錯誤:", err)
      mqtt_connected = False

  temp, hum = read_dht11()
  dist = read_distance()
  water_level = calc_water_pct(dist)

  if hum is None and dist is None:
    alert = False
    alert_code = "SENSOR_ERROR"
  else:
    hum_alert = hum is not None and hum > HUM_LIMIT
    dist_alert = dist is not None and dist > 0 and dist < FULL_DIST
    alert = hum_alert or dist_alert
    if hum_alert and dist_alert:
      alert_code = "ALERT_BOTH"
    elif hum_alert:
      alert_code = "ALERT_HUMIDITY"
    elif dist_alert:
      alert_code = "ALERT_FULL"
    else:
      alert_code = "OK"

  if not alert and mode == "silence":
    mode = "auto"

  status_text = update_led(alert, mode)
  payload = {
      "sid": STUDENT_ID,
      "temperature": temp,
      "humidity": hum,
      "distance": dist,
      "water_level": water_level,
      "alert": alert,
      "silenced": mode == "silence",
      "status": alert_code,
  }
  payload_str = ujson.dumps(payload)
  print("資料:", payload_str, "|", status_text)

  if mqtt_connected and client is not None:
    try:
      client.publish(
          TOPIC_DATA, payload_str.encode("utf-8"), retain=False, qos=0
      )
      print("已發佈至:", TOPIC_DATA)
    except Exception as err:
      print("MQTT 發佈失敗:", err)
      mqtt_connected = False

  time.sleep(INTERVAL_SEC)