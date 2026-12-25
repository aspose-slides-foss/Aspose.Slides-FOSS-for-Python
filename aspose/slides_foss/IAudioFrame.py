from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional
from .IPictureFrame import IPictureFrame

if TYPE_CHECKING:
    from .AudioPlayModePreset import AudioPlayModePreset
    from .IAudio import IAudio


class IAudioFrame(IPictureFrame, ABC):
    """Represents an audio clip on a slide."""
    @property
    @abstractmethod
    def play_mode(self) -> AudioPlayModePreset:
        """Returns or sets the audio play mode. Read/write ."""
        ...

    @play_mode.setter
    @abstractmethod
    def play_mode(self, value: AudioPlayModePreset) -> None:
        ...

    @property
    @abstractmethod
    def embedded(self) -> bool:
        """Determines whether a sound is embedded to a presentation. Read-only ."""
        ...

    @property
    @abstractmethod
    def embedded_audio(self) -> Optional[IAudio]:
        """Returns or sets embedded audio object. Read/write ."""
        ...

    @embedded_audio.setter
    @abstractmethod
    def embedded_audio(self, value: IAudio) -> None:
        ...

    @property
    @abstractmethod
    def as_i_picture_frame(self) -> IPictureFrame:
        """Allows to get base IPictureFrame interface. Read-only ."""
        ...
