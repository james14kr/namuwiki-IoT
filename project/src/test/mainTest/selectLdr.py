import spidev
import math

class selectLdr:
    def __init__(self, spi, spi_lock):
        self.spi         = spi
        self.spi_lock    = spi_lock
        self.ldr_channel = 0
        self.vcc         = 3.3
        self.r_fixed     = 10000

    def readadc(self, adcnum):
        if adcnum > 7 or adcnum < 0:
            return -1
        with self.spi_lock:
            r = self.spi.xfer2([1, (8 + adcnum) << 4, 0])
        data = ((r[1] & 3) << 8) + r[2]
        return data

    def adc_to_lux(self, adc_value):
        if adc_value <= 0:
            return None
        voltage = adc_value / 1023.0 * self.vcc
        if voltage >= self.vcc:
            return None
        r_ldr = self.r_fixed * (self.vcc - voltage) / voltage
        lux   = 10 ** ((math.log10(r_ldr) - 6.36) / -0.8)
        return round(lux, 2)

    def readLdr(self):
        adc_value = self.readadc(self.ldr_channel)
        if adc_value == -1:
            # print("조도 센서 값을 읽지 못했습니다.")
            return None
        lux = self.adc_to_lux(adc_value)
        if lux is None:
            # print("lux 변환 실패")
            return None
        # print(f"조도: {lux} lux")
        return lux
