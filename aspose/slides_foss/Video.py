from __future__ import annotations
import io
from typing import TYPE_CHECKING, Any, Optional

from .IVideo import IVideo
from ._internal.strict_attributes import StrictAttributes

if TYPE_CHECKING:
    from .VideoCollection import VideoCollection


class Video(StrictAttributes, IVideo):
    """Represents an image embedded into a presentation.

    A video belongs to the ``presentation.videos`` collection it was added to
    or loaded from. Its data is written into the file once a video frame shows
    it; a video no frame shows is not saved.
    """

    _collection: VideoCollection
    _data: bytes
    _content_type: str
    _extension: str
    _part_name: Optional[str]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError('Video has no public constructor; use presentation.videos.add_video()')

    @classmethod
    def _create(cls, collection: VideoCollection, data: bytes, content_type: str,
                extension: str, part_name: Optional[str]) -> Video:
        video = cls.__new__(cls)
        video._collection = collection
        video._data = data
        video._content_type = content_type
        video._extension = extension
        video._part_name = part_name
        return video

    @property
    def content_type(self) -> str:
        """Returns a MIME type of an video, encoded in . Read-only ."""
        return self._content_type

    @property
    def binary_data(self) -> list[int]:
        """Returns the copy of an audio's data. In case of large amount of data consider using of method to prevent unnecessary loading of video's data into memory or even OutOfMemoryException. Read-only []."""
        return list(self._data)

    def get_stream(self) -> Any:
        """Returns a new read-only stream over the video's data."""
        return io.BytesIO(self._data)
