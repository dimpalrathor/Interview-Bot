# utils/voice_config.py
import json
import os

class VoiceConfig:
    """Advanced voice configuration manager"""

    def __init__(self, config_file="voice_config.json"):
        self.config_file = config_file
        self.default_config = {
            "tts": {
                "rate": 160,
                "volume": 0.9,
                "pitch": 110,
                "voice_preference": ["zira", "david", "hazel", "eva"],
                "timeout": 10,
                "driver": None   # optional: "sapi5", "nsss", "espeak"
            },
            "stt": {
                "energy_threshold": 3500,
                "dynamic_energy": True,
                "pause_threshold": 1.0,
                "timeout": 8,
                "phrase_limit": 12,
                "language": "en-US"
            },
            "audio": {
                "speech_cooldown": 1.0,
                "auto_listen": True,
                "auto_speak": True,
                "noise_adjust_duration": 3,
                "max_consecutive_errors": 3
            },
            "ui": {
                "show_audio_controls": True,
                "voice_status_indicator": True,
                "auto_test_on_startup": False
            }
        }
        self.config = self.load_config()

    def load_config(self):
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)
                    return self._deep_merge(self.default_config.copy(), loaded)
            else:
                self.save_config(self.default_config)
                return self.default_config.copy()
        except Exception as e:
            print(f"❌ Config load error: {e}")
            return self.default_config.copy()

    def _deep_merge(self, base, update):
        for key, value in update.items():
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                base[key] = self._deep_merge(base[key], value)
            else:
                base[key] = value
        return base

    def save_config(self, config=None):
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config or self.config, f, indent=2)
            return True
        except Exception as e:
            print(f"❌ Config save error: {e}")
            return False

    def get_tts_config(self):
        return self.config.get('tts', self.default_config['tts'])

    def get_stt_config(self):
        return self.config.get('stt', self.default_config['stt'])

    def get_audio_config(self):
        return self.config.get('audio', self.default_config['audio'])

    def get_ui_config(self):
        return self.config.get('ui', self.default_config['ui'])

    def update_setting(self, section, key, value):
        if section in self.config:
            self.config[section][key] = value
            return self.save_config()
        return False

    def reset_to_defaults(self):
        self.config = self.default_config.copy()
        return self.save_config()

    def get_voice_preference(self):
        return self.get_tts_config().get('voice_preference', [])

    def get_speech_rate(self):
        return self.get_tts_config().get('rate', 160)

    def get_volume(self):
        return self.get_tts_config().get('volume', 0.9)

    def is_auto_speak_enabled(self):
        return self.get_audio_config().get('auto_speak', True)

    def is_auto_listen_enabled(self):
        return self.get_audio_config().get('auto_listen', True)

    def get_driver(self):
        """Optional: returns explicit driver name if set in config."""
        return self.get_tts_config().get('driver', None)
