from __future__ import annotations
import io
from typing import TYPE_CHECKING, Any, Optional

from .IAudio import IAudio
from ._internal.strict_attributes import StrictAttributes

if TYPE_CHECKING:
    from .AudioCollection import AudioCollection


class Audio(StrictAttributes, IAudio):
    """Represents an embedded audio file.

    A sound belongs to the ``presentation.audios`` collection it was added to
    or loaded from. Its data is written into the file once an audio frame
    plays it; a sound no frame plays is not saved.
    """

    _collection: AudioCollection
    _data: bytes
    _content_type: str
    _extension: str
    _part_name: Optional[str]

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError('Audio has no public constructor; use presentation.audios.add_audio()')

    @classmethod
    def _create(cls, collection: AudioCollection, data: bytes, content_type: str,
                extension: str, part_name: Optional[str]) -> Audio:
        audio = cls.__new__(cls)
        audio._collection = collection
        audio._data = data
        audio._content_type = content_type
        audio._extension = extension
        audio._part_name = part_name
        return audio

    @property
    def content_type(self) -> str:
        """Returns a MIME type of an audio, encoded in . Read-only ."""
        return self._content_type

    @content_type.setter
    def content_type(self, value: str) -> None:
        if not isinstance(value, str):
            raise TypeError('content_type must be a str, not %s' % type(value).__name__)
        self._content_type = value
        if self._part_name is not None:
            from ._internal.pptx.media_utils import set_media_content_type
            set_media_content_type(self._collection._package, self._part_name, value)

    @property
    def binary_data(self) -> list[int]:
        """Returns the copy of an audio's data. In case of large amount of data consider using of method to prevent unnecessary loading of audio's data into memory or even OutOfMemoryException. Read-only []."""
        return list(self._data)

    def get_stream(self) -> Any:
        """Returns a new read-only stream over the audio's data."""
        return io.BytesIO(self._data)
