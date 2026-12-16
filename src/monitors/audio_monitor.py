import ctypes
import threading
import time
from typing import Callable, Optional

import numpy as np

from src.config import AppConfig
from src.monitors import HealthLevel, MonitorState

try:
    import sounddevice as sd
except Exception:
    sd = None

try:
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
except Exception:
    AudioUtilities = None
    IAudioEndpointVolume = None

COINIT_MULTITHREADED = 0
ole32 = ctypes.windll.ole32


class AudioMonitor:
    """Crash-safe Windows microphone monitor.

    - Uses blocking stream.read() on a Python thread (no PortAudio C-thread GIL callback).
    - Uses COM MTA (COINIT_MULTITHREADED) and caches a single IAudioEndpointVolume
      instance so Python GC on other threads never causes an STA Release() access violation.
    """

    def __init__(self, config: AppConfig, on_update: Callable[[MonitorState], None]):
        self.config = config
        self.on_update = on_update
        self._stop_event = threading.Event()
        self._thread = None

        self._high_noise_since: Optional[float] = None
        self._clip_events_ts: list[float] = []

        # Cached COM references held exclusively on the worker thread
        self._com_enumerator = None
        self._com_device = None
        self._com_interface = None
        self._com_volume = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _init_mute_endpoint(self) -> None:
        self._release_mute_endpoint()
        if AudioUtilities is None or IAudioEndpointVolume is None:
            return
        try:
            self._com_enumerator = AudioUtilities.GetDeviceEnumerator()
            self._com_device = self._com_enumerator.GetDefaultAudioEndpoint(1, 1)
            self._com_interface = self._com_device.Activate(
                IAudioEndpointVolume._iid_, CLSCTX_ALL, None
            )
            self._com_volume = cast(self._com_interface, POINTER(IAudioEndpointVolume))
        except Exception:
            self._release_mute_endpoint()

    def _release_mute_endpoint(self) -> None:
        self._com_volume = None
        self._com_interface = None
        self._com_device = None
        self._com_enumerator = None

    def _is_windows_mic_muted(self) -> Optional[bool]:
        if self._com_volume is None:
            return None
        try:
            return bool(self._com_volume.GetMute())
        except Exception:
            return None

    def _get_default_samplerate(self) -> int:
        try:
            info = sd.query_devices(kind="input")
            sr = int(info.get("default_samplerate", self.config.audio_sample_rate))
            return sr if sr > 0 else self.config.audio_sample_rate
        except Exception:
            return self.config.audio_sample_rate

    def _loop(self) -> None:
        com_inited = False
        try:
            hr = ole32.CoInitializeEx(None, COINIT_MULTITHREADED)
            com_inited = hr in (0, 1)
        except Exception:
            com_inited = False

        try:
            if sd is None:
                self.on_update(
                    MonitorState(
                        level=HealthLevel.ERROR,
                        short_label="Mic: Error",
                        detail="sounddevice library is not installed",
                    )
                )
                return

            while not self._stop_event.is_set():
                try:
                    self._init_mute_endpoint()
                    samplerate = self._get_default_samplerate()
                    chunk_frames = max(512, int(samplerate * 0.1))
                    with sd.InputStream(
                        samplerate=samplerate,
                        blocksize=chunk_frames,
                        channels=1,
                        dtype="float32",
                    ) as stream:
                        window_peak_rms = 0.0
                        window_max_clip = 0.0
                        last_emit = time.monotonic()

                        while not self._stop_event.is_set():
                            indata, _overflowed = stream.read(chunk_frames)
                            if indata is not None and len(indata) > 0:
                                samples = indata[:, 0] if indata.ndim > 1 else indata
                                rms = float(
                                    np.sqrt(np.mean(np.square(samples, dtype=np.float64)))
                                )
                                clip_ratio = float(
                                    np.mean(np.abs(samples) >= self.config.clipping_threshold)
                                )

                                if rms > window_peak_rms:
                                    window_peak_rms = rms
                                if clip_ratio > window_max_clip:
                                    window_max_clip = clip_ratio

                            now = time.monotonic()
                            if now - last_emit >= 0.7:
                                state = self._evaluate(window_peak_rms, window_max_clip)
                                self.on_update(state)
                                window_peak_rms = 0.0
                                window_max_clip = 0.0
                                last_emit = now
                except Exception:
                    self._release_mute_endpoint()
                    self.on_update(
                        MonitorState(
                            level=HealthLevel.WARN,
                            short_label="Mic: Reconnecting",
                            detail="Audio device changed; reconnecting microphone...",
                        )
                    )
                    try:
                        sd._terminate()
                        sd._initialize()
                    except Exception:
                        pass
                    self._stop_event.wait(1.5)
        finally:
            self._release_mute_endpoint()
            if com_inited:
                try:
                    ole32.CoUninitialize()
                except Exception:
                    pass

    def _evaluate(self, rms: float, clip_ratio: float) -> MonitorState:
        muted = self._is_windows_mic_muted()
        if muted is True:
            return MonitorState(
                level=HealthLevel.ERROR,
                short_label="Mic: Muted",
                detail="Windows microphone is muted",
            )

        now = time.monotonic()

        if clip_ratio >= self.config.clipping_ratio_warn:
            self._clip_events_ts.append(now)
        self._clip_events_ts = [t for t in self._clip_events_ts if now - t <= 4.0]
        if len(self._clip_events_ts) >= 2:
            return MonitorState(
                level=HealthLevel.WARN,
                short_label="Mic: Clipping",
                detail="Audio clipping or distortion detected",
            )

        if rms >= self.config.noise_floor_warn_rms:
            if self._high_noise_since is None:
                self._high_noise_since = now
            elif now - self._high_noise_since >= self.config.noise_sustain_sec:
                return MonitorState(
                    level=HealthLevel.WARN,
                    short_label="Mic: High Noise",
                    detail="Sustained high background noise detected",
                )
        else:
            self._high_noise_since = None

        if rms < self.config.low_level_rms:
            return MonitorState(
                level=HealthLevel.OK,
                short_label="Mic: Ready",
                detail="Microphone is active (currently silent)",
            )

        db = float(20.0 * np.log10(max(rms, 1e-6)))
        pct = int(np.clip(((db + 60.0) / 54.0) * 100.0, 1, 100))

        return MonitorState(
            level=HealthLevel.OK,
            short_label=f"Mic: {pct}%",
            detail=f"Microphone healthy (level: {pct}%, {db:.1f} dBFS)",
        )
