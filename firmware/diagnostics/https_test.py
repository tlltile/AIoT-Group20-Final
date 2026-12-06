
import network
import urequests
import gc

wlan = network.WLAN(network.STA_IF)

if not wlan.isconnected():
    print("ERROR: Wi-Fi is not connected")
else:
    print("Wi-Fi connected:", wlan.ifconfig()[0])

    response = None

    try:
        gc.collect()

        response = urequests.get(
            "https://httpbin.org/get"
        )

        print("HTTP Status:", response.status_code)
        print("Response:", response.text[:200])

    except Exception as e:
        print("HTTPS Error:", repr(e))

    finally:
        if response is not None:
            response.close()
        gc.collect()