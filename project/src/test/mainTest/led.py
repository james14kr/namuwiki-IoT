import RPi.GPIO as GPIO

class Led:
    def __init__(self):
        self.pin           = 2
        self.LED_ON_THRESHOLD = 500.0  # 이 값 미만이면 LED ON (실측 후 조정 권장)
        self.LED_OFF_THRESHOLD = 1000.0
        self.is_on         = False  # main.py에서 상태 읽는 용도

        GPIO.setup(self.pin, GPIO.OUT)
        GPIO.output(self.pin, GPIO.LOW)

    def on(self):
        if not self.is_on:
            GPIO.output(self.pin, GPIO.HIGH)
            self.is_on = True
            # print("💡 LED ON")

    def off(self):
        if self.is_on:
            GPIO.output(self.pin, GPIO.LOW)
            self.is_on = False
            # print("💡 LED OFF")

    def runLed(self, lux):
        if lux is not None and lux < self.LED_ON_THRESHOLD:
            self.on()
        elif lux is not None and lux > self.LED_OFF_THRESHOLD:
            self.off()

    def cleanup(self):
        self.off()