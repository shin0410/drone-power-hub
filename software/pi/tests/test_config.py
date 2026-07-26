import unittest
from pathlib import Path

from drone_swarm.config import load_config


class ConfigTest(unittest.TestCase):
    def test_example_configuration_loads(self):
        path = Path(__file__).parents[1] / "config" / "example.toml"
        config = load_config(path)
        self.assertEqual(config.front.i2c_address, 0x42)
        self.assertEqual(config.rear.i2c_address, 0x43)
        self.assertFalse(config.control.enabled)
        self.assertNotEqual(config.front.sensor_id, config.rear.sensor_id)


if __name__ == "__main__":
    unittest.main()
