# import board
# import adafruit_dht
# import time

# class selectTempHumidity:
#     def __init__(self):
#         self.dhtDevice     = adafruit_dht.DHT22(board.D17, use_pulseio=False)
#         self.last_temp     = None  # 마지막 정상값 저장
#         self.last_humidity = None

#     def readTemp(self, retry=5, delay=0.5):
#         for i in range(retry):
#             try:
#                 temp_c   = self.dhtDevice.temperature
#                 humidity = self.dhtDevice.humidity

#                 if temp_c is not None and humidity is not None:
#                     self.last_temp     = temp_c
#                     self.last_humidity = humidity
#                     # print(f"온도: {temp_c:.1f} °C  습도: {humidity:.1f} %")
#                     return temp_c, humidity

#             except RuntimeError as e:
#                 # print(f"[DHT22 재시도 {i+1}/{retry}] {e}")
#                 time.sleep(delay)

#             except Exception as e:
#                 # print(f"[DHT22 심각한 오류] {e}")
#                 self.dhtDevice.exit()
#                 time.sleep(1)
#                 self.dhtDevice = adafruit_dht.DHT22(board.D17, use_pulseio=False)  # 센서 재초기화
#                 break

#         # 재시도 전부 실패 시 → 마지막 정상값 사용
#         if self.last_temp is not None:
#             # print(f"[DHT22] 읽기 실패 → 마지막 정상값 사용: {self.last_temp:.1f}°C / {self.last_humidity:.1f}%")
#             return self.last_temp, self.last_humidity

#         # print("[DHT22] 읽기 완전 실패")
#         return None, None

import board
import adafruit_dht
import time
from logger import log_error  # ← 추가

class selectTempHumidity:
    def __init__(self):
        self.dhtDevice     = adafruit_dht.DHT22(board.D17, use_pulseio=False)
        self.last_temp     = None
        self.last_humidity = None

    def readTemp(self, retry=5, delay=0.5):
        had_error = False
        for i in range(retry):
            try:
                temp_c   = self.dhtDevice.temperature
                humidity = self.dhtDevice.humidity

                if temp_c is not None and humidity is not None:
                    self.last_temp     = temp_c
                    self.last_humidity = humidity
                    if had_error : 
                        return temp_c, humidity, True
                    return temp_c, humidity, False

            except RuntimeError as e:
                had_error = True
                time.sleep(delay)

            except Exception as e:
                had_error = True
                self.dhtDevice.exit()
                time.sleep(1)
                self.dhtDevice = adafruit_dht.DHT22(board.D17, use_pulseio=False)
                break

        # 재시도 전부 실패 시 → 마지막 정상값 사용
        if self.last_temp is not None:
            log_error('temp', f"읽기 실패 → 마지막 정상값 사용: {self.last_temp:.1f}°C / {self.last_humidity:.1f}%")
            return self.last_temp, self.last_humidity, True

        log_error('temp', "읽기 완전 실패 → None 반환")
        return None, None, False