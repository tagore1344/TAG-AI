"""Compatibility shim for the service-layer microphone broker.

Older voice-engine modules import this module from the repository root.
Keep that import path working while the implementation lives in services/.
"""

from services.microphone_broker import (
    MicState,
    MicrophoneResourceBroker,
    mic_broker,
)

__all__ = ["MicState", "MicrophoneResourceBroker", "mic_broker"]
