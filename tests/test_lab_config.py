import json
import tempfile
import unittest
from pathlib import Path
from lab_config import load_config


class TestLabConfig(unittest.TestCase):
    def test_plantilla_valida(self):
        cfg = load_config(Path(__file__).resolve().parents[1] / "configuracion_lab.example.json")
        self.assertEqual(cfg["broker_port"], 1883)
        self.assertEqual(cfg["broker_host"], "127.0.0.1")
        self.assertEqual(cfg["ethernet_adapter"], "")
        self.assertEqual(cfg["mqtt_topic"], "lab/esp32/telemetry")

    def test_rechazar_claves_desconocidas(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "config.json"
            p.write_text(json.dumps({"api_key": "NO_PUBLICAR"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(p)

    def test_rechazar_puerto_no_entero(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "config.json"
            p.write_text(json.dumps({"broker_port": "1883"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(p)

    def test_rechazar_topic_con_comodines(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "config.json"
            p.write_text(json.dumps({"mqtt_topic": "lab/#"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(p)

if __name__ == "__main__":
    unittest.main()
