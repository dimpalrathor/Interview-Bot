# utils/audio_utils.py
import speech_recognition as sr
import pyttsx3
import threading
import queue
import time
import warnings
import platform
from utils.voice_config import VoiceConfig

warnings.filterwarnings("ignore")


class AudioHandler:
    """
    Simplified Audio Handler with Reliable TTS
    """

    def __init__(self):
        # Initialize all attributes first
        self.recognizer = sr.Recognizer()
        self.microphone = None
        self.tts_engine = None
        self.tts_initialized = False
        self.is_speaking = False

        # Simple queue for speech
        self.speech_queue = queue.Queue()
        self._speech_worker_stop = threading.Event()
        self._speech_worker_thread = None
        self._tts_lock = threading.Lock()

        # Load configuration
        self.config = VoiceConfig()
        self.speech_cooldown = self.config.get_audio_config().get("speech_cooldown", 1.0)

        # Initialize systems
        self._initialize_tts()
        self._initialize_microphone()
        self._start_speech_worker()

    def _initialize_tts(self):
        """Initialize Text-to-Speech engine with robust error handling."""
        try:
            print("🔄 Initializing TTS engine...")
            self.tts_engine = pyttsx3.init()
            tts_cfg = self.config.get_tts_config()

            # Apply settings
            self.tts_engine.setProperty('rate', tts_cfg.get("rate", 160))
            self.tts_engine.setProperty('volume', tts_cfg.get("volume", 0.9))

            # Voice selection
            voices = self.tts_engine.getProperty('voices')
            preferred_voices = [v.lower() for v in tts_cfg.get("voice_preference", [])]
            
            voice_found = False
            for v in voices:
                if any(pref in (v.name or "").lower() for pref in preferred_voices):
                    self.tts_engine.setProperty('voice', v.id)
                    print(f"🎙️ Using voice: {v.name}")
                    voice_found = True
                    break
            
            if not voice_found and voices:
                # Use first available voice
                self.tts_engine.setProperty('voice', voices[0].id)
                print(f"🎙️ Using default voice: {voices[0].name}")

            # Test TTS immediately
            print("🔊 Testing TTS with quick message...")
            self.tts_engine.say("TTS ready")
            self.tts_engine.runAndWait()
            time.sleep(0.5)  # Small delay after test

            self.tts_initialized = True
            print("✅ TTS initialized successfully.")
            return True
            
        except Exception as e:
            print(f"❌ TTS initialization failed: {e}")
            self.tts_engine = None
            self.tts_initialized = False
            return False

    def _initialize_microphone(self):
        """Setup microphone with noise calibration."""
        try:
            print("🔍 Looking for microphones...")
            self.microphone = sr.Microphone()
            with self.microphone as source:
                noise_dur = self.config.get_audio_config().get("noise_adjust_duration", 3)
                print("🔊 Calibrating for ambient noise...")
                self.recognizer.adjust_for_ambient_noise(source, duration=noise_dur)
            print("✅ Microphone initialized successfully.")
        except Exception as e:
            print(f"❌ Microphone setup failed: {e}")
            self.microphone = None

    def _start_speech_worker(self):
        """Start a background thread for queued speech jobs."""
        if self._speech_worker_thread and self._speech_worker_thread.is_alive():
            return

        def worker():
            while not self._speech_worker_stop.is_set():
                try:
                    job = self.speech_queue.get(timeout=0.5)
                except queue.Empty:
                    continue

                if job is None:
                    break

                text = job.get('text', '')
                ev = job.get('event', None)
                blocking = job.get('blocking', False)

                if not text:
                    continue

                try:
                    if blocking:
                        # For blocking calls, use direct method
                        success = self._speak_direct(text)
                    else:
                        # For non-blocking, use queue method
                        success = self._speak_queued(text)
                        
                    if isinstance(ev, threading.Event):
                        ev.set()
                        
                except Exception as e:
                    print(f"❌ Speech playback failed: {e}")
                    if isinstance(ev, threading.Event):
                        ev.set()
                finally:
                    self.speech_queue.task_done()

        self._speech_worker_thread = threading.Thread(target=worker, daemon=True)
        self._speech_worker_thread.start()

    def _speak_direct(self, text):
        """Direct synchronous text speaking."""
        if not text or not self.tts_engine:
            return False

        try:
            self.is_speaking = True
            print(f"🔊 Speaking directly: {text[:60]}...")
            
            # Clean text
            clean_text = self._clean_text(text)
            
            # Speak directly
            self.tts_engine.say(clean_text)
            self.tts_engine.runAndWait()
            
            # Brief cooldown
            time.sleep(0.5)
            print("✅ Direct speech completed")
            return True
            
        except RuntimeError as e:
            if "run loop already started" in str(e).lower():
                print("🔄 TTS run loop conflict - resetting")
                self._reset_tts_simple()
                # Retry once
                try:
                    if self.tts_engine:
                        self.tts_engine.say(text)
                        self.tts_engine.runAndWait()
                        time.sleep(0.5)
                        return True
                except:
                    return False
            return False
        except Exception as e:
            print(f"❌ Direct speech error: {e}")
            return False
        finally:
            self.is_speaking = False

    def _speak_queued(self, text):
        """Queued text speaking for non-blocking operations."""
        if not text or not self.tts_engine:
            return False

        try:
            self.is_speaking = True
            clean_text = self._clean_text(text)
            self.tts_engine.say(clean_text)
            self.tts_engine.runAndWait()
            time.sleep(0.3)
            return True
        except Exception as e:
            print(f"❌ Queued speech error: {e}")
            return False
        finally:
            self.is_speaking = False

    def speak_blocking(self, text, timeout=10):
        """
        Speak text synchronously for critical messages (questions).
        This is the main method for questions.
        """
        if not text:
            print("❌ No text to speak")
            return False

        print(f"🔊 SPEAK BLOCKING: {text[:80]}...")
        
        # Ensure TTS is ready
        if not self.check_tts_health():
            print("🔄 TTS not healthy, attempting reset...")
            if not self._reset_tts_simple():
                print("❌ TTS reset failed")
                return False

        # Use direct synchronous speaking for questions
        try:
            success = self._speak_direct(text)
            if success:
                print("✅ Speak blocking completed successfully")
            else:
                print("❌ Speak blocking failed")
            return success
            
        except Exception as e:
            print(f"❌ Speak blocking exception: {e}")
            return False

    def speak_text(self, text, priority=False):
        """Speak text asynchronously."""
        if not text:
            return False

        try:
            self.speech_queue.put({
                'text': text, 
                'event': None, 
                'blocking': False
            })
            return True
        except Exception as e:
            print(f"❌ Error queueing speech: {e}")
            return False

    def stop_current_speech(self):
        """Stop ongoing speech safely."""
        try:
            if self.tts_engine:
                self.tts_engine.stop()
                print("🛑 Stopped current speech")
        except Exception as e:
            print(f"⚠️ Stop speech warning: {e}")
        
        self.is_speaking = False
        
        # Clear speech queue safely
        self._clear_speech_queue()

    def _clear_speech_queue(self):
        """Clear all queued TTS tasks safely."""
        try:
            while True:
                self.speech_queue.get_nowait()
                self.speech_queue.task_done()
        except queue.Empty:
            pass
        except Exception as e:
            print(f"⚠️ Queue clearing warning: {e}")

    def listen_for_speech(self, timeout=8, phrase_time_limit=15):
        """Listen from microphone and convert speech to text."""
        if not self.microphone:
            print("❌ No microphone available.")
            return "error"

        try:
            stt_cfg = self.config.get_stt_config()
            with self.microphone as source:
                self.recognizer.energy_threshold = stt_cfg.get("energy_threshold", 3500)
                self.recognizer.pause_threshold = stt_cfg.get("pause_threshold", 1.0)
                self.recognizer.dynamic_energy_threshold = stt_cfg.get("dynamic_energy", True)

                print("🎧 Listening for your answer...")
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)

            print("🔄 Recognizing speech...")
            try:
                text = self.recognizer.recognize_google(audio, language=stt_cfg.get("language", "en-US"))
            except Exception:
                text = self.recognizer.recognize_google(audio)

            print(f"✅ Recognized: {text}")
            return text
        except sr.WaitTimeoutError:
            print("⏰ Listening timeout")
            return "timeout"
        except sr.UnknownValueError:
            print("❓ Could not understand speech")
            return "unknown"
        except Exception as e:
            print(f"❌ STT Error: {e}")
            return "error"

    def check_tts_health(self):
        """Check if TTS is healthy."""
        return self.tts_initialized and self.tts_engine is not None

    def _reset_tts_simple(self):
        """Simple TTS reset."""
        try:
            print("🔄 Resetting TTS engine...")
            if self.tts_engine:
                try:
                    self.tts_engine.stop()
                except:
                    pass
                self.tts_engine = None
            
            # Reinitialize
            time.sleep(1.0)
            self.tts_engine = pyttsx3.init()
            
            # Reapply settings
            tts_cfg = self.config.get_tts_config()
            self.tts_engine.setProperty('rate', tts_cfg.get("rate", 160))
            self.tts_engine.setProperty('volume', tts_cfg.get("volume", 0.9))
            
            self.tts_initialized = True
            print("✅ TTS reset successful")
            return True
            
        except Exception as e:
            print(f"❌ TTS reset failed: {e}")
            self.tts_engine = None
            self.tts_initialized = False
            return False

    def _clean_text(self, text):
        """Sanitize text before speaking."""
        if not text:
            return ""
        # Remove markdown and special characters that might break TTS
        clean = text.replace("*", "").replace("_", "").replace("#", "").replace("`", "")
        clean = clean.replace("[", "").replace("]", "").replace("(", "").replace(")", "")
        clean = clean.replace('"', '').replace("'", "")
        return clean.strip()

    def stop_all_speech(self):
        """Completely stop all speech and threads."""
        self._speech_worker_stop.set()
        
        try:
            self.speech_queue.put_nowait(None)
        except:
            pass
            
        self.stop_current_speech()

    def test_voice(self):
        """Quick test for voice system."""
        print("🔊 Testing voice system with blocking speech...")
        try:
            # Test with a simple message using blocking method
            success = self.speak_blocking("Voice system test completed. This is a test message.", timeout=8)
            print(f"✅ Voice test {'PASSED' if success else 'FAILED'}")
            return success
        except Exception as e:
            print(f"❌ Voice test failed with exception: {e}")
            return False

    def speak_with_fallback(self, text, timeout=10):
        """Try pyttsx3 first, fallback to system TTS if available."""
        try:
            # Try primary TTS first
            if self.speak_blocking(text, timeout):
                return True
            
            # Fallback to system command (Windows)
            if platform.system() == "Windows":
                return self._windows_tts_fallback(text, timeout)
                    
            return False
        except Exception as e:
            print(f"❌ All TTS methods failed: {e}")
            return False

    def _windows_tts_fallback(self, text, timeout):
        """Windows-specific TTS fallback."""
        try:
            import subprocess
            # Use Windows built-in TTS
            clean_text = text.replace('"', '""')
            result = subprocess.run(
                ['powershell', '-Command', 
                 f'Add-Type -AssemblyName System.Speech; '
                 f'$speak = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
                 f'$speak.Speak("{clean_text}");'],
                timeout=timeout,
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                print("✅ Used Windows fallback TTS")
                return True
        except subprocess.TimeoutExpired:
            print("⏰ Windows TTS timeout")
        except Exception as e:
            print(f"❌ Windows TTS fallback failed: {e}")
        return False

    def get_voice_status(self):
        """Get voice system status."""
        return {
            'tts_available': self.tts_initialized,
            'microphone_available': self.microphone is not None,
            'is_speaking': self.is_speaking
        }