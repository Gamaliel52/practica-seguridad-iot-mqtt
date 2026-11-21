import unittest
from unittest.mock import patch
import sim_core


class TestMotorSimulado(unittest.TestCase):
    def test_muestra_manual(self):
        reading = sim_core.make_sample(9, "abc123", 4.2, "Manual", 21.4, 54.0)
        self.assertEqual(reading["sequence"], 9)
        self.assertEqual(reading["temperature_c"], 21.4)
        self.assertEqual(reading["humidity_pct"], 54.0)

    def test_falla_sensor(self):
        reading = sim_core.make_sample(1, "boot123", 2, "Falla de sensor", 25, 50)
        self.assertIsNone(reading["temperature_c"])
        self.assertEqual(reading["sensor_error"], "DHT22_READ_ERROR")

    def test_interfaz_explicita_evitar_virtualbox(self):
        interfaces = [
            {"name": "Ethernet 3", "ip": "192.0.2.1", "up": True, "type": "Ethernet"},
            {"name": "Ethernet 2", "ip": "192.0.2.10", "up": True, "type": "Ethernet"},
        ]
        with patch.object(sim_core, "network_interfaces", return_value=interfaces):
            self.assertEqual(sim_core.ipv4_for("Ethernet", "Ethernet 2"), "192.0.2.10")
            self.assertEqual(sim_core.ipv4_for("Ethernet", "Ethernet 8"), "No detectada")

if __name__ == "__main__":
    unittest.main()
