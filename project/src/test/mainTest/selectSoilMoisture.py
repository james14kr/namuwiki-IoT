import spidev

class selectSoilMoisture:
    def __init__(self, spi, spi_lock):
        self.moisture_channel = 7
        self.spi      = spi
        self.spi_lock = spi_lock

    def readChannel(self):
        with self.spi_lock:
            val  = self.spi.xfer2([1, (8 + self.moisture_channel) << 4, 0])
        data = ((val[1] & 3) << 8) + val[2]
        return data

    def convertPercent(self, data):
        return 100.0 - round((data * 100) / float(1023), 1)

    def run(self):
        val     = self.readChannel()
        percent = self.convertPercent(val)
        # if val != 0:
            # print(f"토양수분: {percent} %")
        return percent
