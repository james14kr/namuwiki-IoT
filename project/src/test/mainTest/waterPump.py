import RPi.GPIO as GPIO
import time
import threading

class waterPump:
    def __init__(self):
        self.AIA = 14
        self.AIB = 15

        GPIO.setup(self.AIA, GPIO.OUT)
        GPIO.output(self.AIA, GPIO.LOW)
        GPIO.setup(self.AIB, GPIO.OUT)
        GPIO.output(self.AIB, GPIO.LOW)

        self.best_dry = 40      # 40% 이하면 펌프 ON
        self._running = False   # main.py에서 상태 읽는 용도 + 중복 방지

    def pumpOn(self, sec=10):
        if self._running:
            # print("💧 펌프 이미 동작 중 (중복 방지)")
            return

        def _pump():
            self._running = True
            # print("💧 펌프 ON")
            GPIO.output(self.AIA, GPIO.LOW)
            GPIO.output(self.AIB, GPIO.HIGH)
            time.sleep(sec)       # 별도 스레드에서 대기 (메인 루프 안 멈춤)
            GPIO.output(self.AIA, GPIO.LOW)
            GPIO.output(self.AIB, GPIO.LOW)
            # print("💧 펌프 OFF")
            self._running = False

        t = threading.Thread(target=_pump, daemon=True)
        t.start()

    def runPump(self, moisture_value):
        if moisture_value is not None and moisture_value <= self.best_dry:
            self.pumpOn(sec=10)

    def cleanup(self):
        GPIO.output(self.AIA, GPIO.LOW)
        GPIO.output(self.AIB, GPIO.LOW)