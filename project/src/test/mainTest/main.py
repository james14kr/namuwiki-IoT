import time
import threading
import spidev
import RPi.GPIO as GPIO
import pymysql
import os 

from selectTempHumidity import selectTempHumidity
from selectLdr          import selectLdr
from selectSoilMoisture import selectSoilMoisture
from motor              import Motor
from waterPump          import waterPump
from led                import Led
from logger             import log_sensor, log_db, log_system, log_error
from dotenv             import load_dotenv

load_dotenv()  # .env 파일 로드

# ── GPIO / SPI 초기화 ────────────────────────────────
GPIO.setwarnings(False)
GPIO.setmode(GPIO.BCM)

spi = spidev.SpiDev()
spi.open(0, 0)
spi.max_speed_hz = 100000
spi_lock = threading.Lock()

# ── DB 전역 연결 1개 유지 ────────────────────────────
DB_CONFIG = {
    'host': os.environ['DB_HOST'],
    'user': os.environ['DB_USER'],
    'password': os.environ['DB_PASSWORD'],
    'db': os.environ['DB_NAME'],
}

DEVICE_ID = 'NAMU-2026-3437'
conn      = pymysql.connect(**DB_CONFIG)
db_lock   = threading.Lock()

# ── 센서 / 액추에이터 초기화 ─────────────────────────
temp     = selectTempHumidity()
ldr      = selectLdr(spi, spi_lock)
moisture = selectSoilMoisture(spi, spi_lock)
fan      = Motor()
pump     = waterPump()
led      = Led()

stop_event = threading.Event()

# ── 공유 센서값 저장소 ───────────────────────────────
sensor_data = {
    'temp_c'   : None,
    'humidity' : None,
    'lux'      : None,
    'soil'     : None,
}

# ── 이전 센서값 저장소 (변화 감지용) ─────────────────
prev_sensor_data = {
    'temp_c'   : None,
    'humidity' : None,
    'lux'      : None,
    'soil'     : None,
}

# ── 변화 감지 임계값 ─────────────────────────────────
CHANGE_THRESHOLD = {
    'temp_c'   : 1.0,
    'humidity' : 10.0,
    'lux'      : 500.0,
    'soil'     : 10.0,
}

# ── 주기 저장 설정 ───────────────────────────────────
LAST_SAVE_TIME = 0
SAVE_INTERVAL  = 600
save_lock      = threading.Lock()

def should_save(force=False):
    global LAST_SAVE_TIME
    now = time.time()
    with save_lock:
        if force or now - LAST_SAVE_TIME >= SAVE_INTERVAL:
            LAST_SAVE_TIME = now
            return True
    return False

# ── 공유 액추에이터 상태 저장소 (0: OFF, 1: ON) ───────
actuator_data = {
    'fan_status'  : 0,
    'led_status'  : 0,
    'pump_status' : 0,
}

data_lock = threading.Lock()

# ── 센서값 변화 감지 함수 ────────────────────────────
def is_sensor_changed(key, new_value):
    prev = prev_sensor_data[key]
    if prev is None:
        return True
    return abs(new_value - prev) >= CHANGE_THRESHOLD[key]

# ── DB에서 임계값 읽기 ────────────────────────────────
def get_threshold():
    try:
        with db_lock:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT TEMP_MIN, TEMP_MAX,
                           HUMIDITY_MIN, HUMIDITY_MAX,
                           SOIL_MIN, SOIL_MAX,
                           LUX_MIN, LUX_MAX
                    FROM DEVICE_ACTUATOR_STANDARD
                    WHERE CROPS = 'default'
                """)
                return cursor.fetchone()
    except Exception as e:
        log_error('threshold', str(e))
        return None

# ── DB에서 수동 제어 override 읽기 ───────────────────
def get_override():
    try:
        with db_lock:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT FAN_OVERRIDE, LED_OVERRIDE, PUMP_OVERRIDE
                    FROM DEVICE
                    WHERE DEVICE_ID = %s
                """, (DEVICE_ID,))
                return cursor.fetchone()
    except Exception as e:
        log_error('override', str(e))
        return None

# ── DB INSERT 함수 ───────────────────────────────────
def insert_to_db():
    with data_lock:
        temp_c      = sensor_data['temp_c']
        humidity    = sensor_data['humidity']
        lux         = sensor_data['lux']
        soil        = sensor_data['soil']
        fan_status  = actuator_data['fan_status']
        led_status  = actuator_data['led_status']
        pump_status = actuator_data['pump_status']

    if None in (temp_c, humidity, lux, soil):
        log_db(False, reason='NULL값 감지 → INSERT 생략')
        return

    try:
        with db_lock:
            with conn.cursor() as cursor:
                sql = """
                    INSERT INTO namuwiki.SENSOR_DATA
                        (DEVICE_ID, LDR_VALUE, SOIL_MOISTURE_VALUE, TEMP_C, HUMIDITY,
                         FAN_STATUS, LED_STATUS, PUMP_STATUS)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """
                cursor.execute(sql, (
                    DEVICE_ID, lux, soil, temp_c, humidity,
                    fan_status, led_status, pump_status
                ))
            conn.commit()
            log_db(True,
                   temp_c=temp_c, humidity=humidity, lux=lux, soil=soil,
                   fan=fan_status, led=led_status, pump=pump_status)
    except Exception as e:
        conn.rollback()
        log_db(False, reason=str(e))

# ── 스레드 1 : 온습도 ────────────────────────────────
def temp_thread():
    prev_fan = None

    while not stop_event.is_set():
        try:
            temp_c, humidity, is_fallback = temp.readTemp()

            if temp_c is None or humidity is None:
                time.sleep(3)
                continue

            if is_fallback : 
                log_error('temp', f"읽기 실패 → 마지막 정상값 사용: {temp_c:.1f}°C / {humidity:.1f}%")

            # 임계값 DB에서 읽어서 주입
            row = get_threshold()
            if row:
                fan.safe_temp     = row[0]  # TEMP_MIN
                fan.max_temp      = row[1]  # TEMP_MAX
                fan.safe_humidity = row[2]  # HUMIDITY_MIN
                fan.max_humidity  = row[3]  # HUMIDITY_MAX

            # override 확인
            override = get_override()
            fan_override = override[0] if override else None

            if fan_override is not None:
                # 수동 모드: 강제 ON/OFF
                if fan_override == 1:
                    fan.motorOn()
                else:
                    fan.motorOff()
            else:
                # 자동 모드: 기존 로직 유지
                fan.runMotor(temp_c, humidity)

            current_fan = 1 if fan.is_running else 0

            with data_lock:
                sensor_data['temp_c']       = temp_c
                sensor_data['humidity']     = humidity
                actuator_data['fan_status'] = current_fan

            sensor_changed   = is_sensor_changed('temp_c', temp_c) or \
                               is_sensor_changed('humidity', humidity)
            actuator_changed = current_fan != prev_fan

            if sensor_changed or actuator_changed or should_save() or is_fallback:
                reason_parts = []
                if sensor_changed:   reason_parts.append('센서변화')
                if actuator_changed: reason_parts.append('팬상태변화')
                if is_fallback: reason_parts.append('마지막 정상 값 ')
                reason = ', '.join(reason_parts)

                log_sensor('temp',
                           temp_c=temp_c, humidity=humidity,
                           fan=current_fan, reason=reason)

                with data_lock:
                    prev_sensor_data['temp_c']   = temp_c
                    prev_sensor_data['humidity'] = humidity
                prev_fan = current_fan
                insert_to_db()

        except Exception as e:
            log_error('temp', str(e))
        time.sleep(3)

# ── 스레드 2 : 조도 ──────────────────────────────────
def ldr_thread():
    prev_led = None

    while not stop_event.is_set():
        try:
            lux = ldr.readLdr()

            if lux is None:
                time.sleep(2)
                continue

           # 임계값 DB에서 읽어서 주입
            row = get_threshold()
            if row:
                led.LED_ON_THRESHOLD  = row[6]  # LUX_MIN
                led.LED_OFF_THRESHOLD = row[7]  # LUX_MAX

            # override 확인
            override = get_override()
            led_override = override[1] if override else None

            if led_override is not None:
                # 수동 모드: 강제 ON/OFF
                if led_override == 1:
                    led.on()
                else:
                    led.off()
            else:
                # 자동 모드: 기존 로직 유지
                led.runLed(lux)

            current_led = 1 if led.is_on else 0

            with data_lock:
                sensor_data['lux']          = lux
                actuator_data['led_status'] = current_led

            sensor_changed   = is_sensor_changed('lux', lux)
            actuator_changed = current_led != prev_led

            if sensor_changed or actuator_changed or should_save():
                reason_parts = []
                if sensor_changed:   reason_parts.append('센서변화')
                if actuator_changed: reason_parts.append('LED상태변화')
                reason = ', '.join(reason_parts)

                log_sensor('ldr',
                           lux=lux, led=current_led, reason=reason)

                with data_lock:
                    prev_sensor_data['lux'] = lux
                prev_led = current_led
                insert_to_db()

        except Exception as e:
            log_error('ldr', str(e))
        time.sleep(2)

# ── 스레드 3 : 토양수분 ──────────────────────────────
def soil_thread():
    prev_pump = None

    while not stop_event.is_set():
        try:
            soil = moisture.run()

            if soil is None:
                time.sleep(2)
                continue

            # 임계값 DB에서 읽어서 주입
            row = get_threshold()
            if row:
                pump.best_dry = row[4]  # SOIL_MIN

            # override 확인
            override = get_override()
            pump_override = override[2] if override else None

            if pump_override is not None:
                # 수동 모드: 강제 ON/OFF
                if pump_override == 1:
                    pump.pumpOn()
                else:
                    pump._running = False
                    GPIO.output(pump.AIA, GPIO.LOW)
                    GPIO.output(pump.AIB, GPIO.LOW)
            else:
                # 자동 모드: 기존 로직 유지
                pump.runPump(soil)

            current_pump = 1 if pump._running else 0

            with data_lock:
                sensor_data['soil']          = soil
                actuator_data['pump_status'] = current_pump

            sensor_changed   = is_sensor_changed('soil', soil)
            actuator_changed = current_pump != prev_pump

            if sensor_changed or actuator_changed or should_save():
                reason_parts = []
                if sensor_changed:   reason_parts.append('센서변화')
                if actuator_changed: reason_parts.append('펌프상태변화')
                reason = ', '.join(reason_parts)

                log_sensor('soil',
                           soil=soil, pump=current_pump, reason=reason)

                with data_lock:
                    prev_sensor_data['soil'] = soil
                prev_pump = current_pump
                insert_to_db()

        except Exception as e:
            log_error('soil', str(e))
        time.sleep(2)

# ── 스레드 시작 ──────────────────────────────────────
threads = [
    threading.Thread(target=temp_thread, daemon=True, name='온습도'),
    threading.Thread(target=ldr_thread,  daemon=True, name='조도'),
    threading.Thread(target=soil_thread, daemon=True, name='토양수분'),
]

try:
    for t in threads:
        t.start()
        log_system(f'{t.name} 스레드 시작')

    while True:
        time.sleep(1)

except KeyboardInterrupt:
    log_system('Ctrl+C → 종료 중...')

finally:
    stop_event.set()
    for t in threads:
        t.join(timeout=5)
    fan.cleanup()
    pump.cleanup()
    led.cleanup()
    spi.close()
    conn.close()
    GPIO.cleanup()
    log_system('종료 완료')