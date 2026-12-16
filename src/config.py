from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class AppConfig:
    # Network & Wi-Fi monitoring
    network_check_interval_sec: float = 2.0
    network_targets: List[Tuple[str, int]] = field(
        default_factory=lambda: [
            ("1.1.1.1", 443),
            ("8.8.8.8", 443),
            ("bale.ai", 443),
        ]
    )
    network_timeout_sec: float = 2.0
    latency_warn_ms: float = 220.0
    packet_loss_warn_ratio: float = 0.25
    history_window: int = 8
    wifi_check_interval_sec: float = 8.0
    wifi_warn_percent: int = 45
    wifi_error_percent: int = 25

    # Battery monitoring
    battery_check_interval_sec: float = 15.0
    battery_warn_percent: int = 20
    battery_error_percent: int = 10

    # Audio / Microphone monitoring
    audio_sample_rate: int = 16000
    audio_block_size: int = 1024
    clipping_threshold: float = 0.92
    clipping_ratio_warn: float = 0.03
    noise_floor_warn_rms: float = 0.14
    noise_sustain_sec: float = 4.0
    low_level_rms: float = 0.002

    # Active call / stream monitoring
    call_check_interval_sec: float = 2.0
    meeting_process_keywords: Tuple[str, ...] = (
        "bale",
        "chrome",
        "msedge",
        "firefox",
        "brave",
        "zoom",
        "teams",
        "skype",
        "discord",
        "adobeconnect",
        "connect",
        "meet",
        "webex",
    )
    stream_stall_kbps: float = 1.5
    stream_stall_sustain_sec: float = 8.0
    call_drop_grace_sec: float = 8.0

    # Screen sharing monitoring
    screen_check_interval_sec: float = 1.5
    screenshare_window_keywords: Tuple[str, ...] = (
        "is sharing your screen",
        "sharing your screen",
        "sharing this screen",
        "you are screen sharing",
        "stop sharing",
        "اشتراک‌گذاری صفحه",
        "در حال اشتراک‌گذاری",
    )
    screenshare_active_kbps: float = 65.0
    screenshare_active_sustain_sec: float = 6.0
    screenshare_drop_kbps: float = 12.0
    screenshare_drop_sustain_sec: float = 8.0

    # Alerts
    alert_cooldown_sec: float = 12.0
    alert_sound_enabled: bool = True

    # Overlay HUD
    topmost_refresh_ms: int = 750
    overlay_opacity: float = 0.92
