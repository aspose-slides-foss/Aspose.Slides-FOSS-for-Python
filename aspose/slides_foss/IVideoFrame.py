from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional
from .IPictureFrame import IPictureFrame

if TYPE_CHECKING:
    from .IVideo import IVideo


class IVideoFrame(IPictureFrame, ABC):
    """Represents a video clip on a slide."""
    @property
    @abstractmethod
    def embedded_video(self) -> Optional[IVideo]:
        """Returns or sets embedded video object. Read/write ."""
        ...

    @embedded_video.setter
    @abstractmethod
    def embedded_video(self, value: IVideo) -> None:
        ...

    @property
    @abstractmethod
    def as_i_picture_frame(self) -> IPictureFrame:
        """Allows to get base IPictureFrame interface. Read-only ."""
        ...
