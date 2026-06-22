import RPi.GPIO as GPIO

class Motor:
    def __init__(self):
        self.AIA = 5
        self.AIB = 6

        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.AIA, GPIO.OUT)
        GPIO.output(self.AIA, GPIO.LOW)
        GPIO.setup(self.AIB, GPIO.OUT)
        GPIO.output(self.AIB, GPIO.LOW)

        self.max_temp      = 25.7   # 이 온도 이상이면 팬 ON
        self.max_humidity  = 60.0   # 이 습도 이상이면 팬 ON
        self.safe_temp     = 25.6   # 이 온도 이하면 팬 OFF
        self.safe_humidity = 55.0   # 이 습도 이하면 팬 OFF
        self.is_running    = False  # main.py에서 상태 읽는 용도

    def motorOn(self):
        if not self.is_running:
            # print("🌀 팬 모터 ON")
            GPIO.output(self.AIA, GPIO.LOW)
            GPIO.output(self.AIB, GPIO.HIGH)
            self.is_running = True

    def motorOff(self):
        if self.is_running:
            # print("⛔ 팬 모터 OFF")
            GPIO.output(self.AIA, GPIO.LOW)
            GPIO.output(self.AIB, GPIO.LOW)
            self.is_running = False

    def runMotor(self, temp, humidity):
        if temp is None or humidity is None:
            return
        # print(f"온도: {temp:.1f}°C / 습도: {humidity:.1f}%")
        if temp >= self.max_temp or humidity >= self.max_humidity:
            self.motorOn()
        elif temp <= self.safe_temp and humidity <= self.safe_humidity:
            self.motorOff()

    def cleanup(self):
        self.motorOff()