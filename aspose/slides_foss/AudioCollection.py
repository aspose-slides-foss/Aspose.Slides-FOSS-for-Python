from __future__ import annotations
from typing import TYPE_CHECKING, Any

from .IAudioCollection import IAudioCollection
from ._internal.base_collection import BaseCollection

if TYPE_CHECKING:
    from .Audio import Audio
    from .IAudio import IAudio
    from ._internal.opc import OpcPackage


class AudioCollection(BaseCollection, IAudioCollection):
    """Represents a collection of embedded audio files."""

    def _init_internal(self, package: OpcPackage) -> None:
        """Collect the sounds the package already holds: its parts of an audio content type."""
        from .Audio import Audio
        from ._internal.pptx.media_utils import media_parts
        self._package = package
        self._audios: list[Audio] = []
        for part_name, content_type, data in media_parts(package, 'audio/'):
            extension = part_name.rsplit('.', 1)[-1] if '.' in part_name else ''
            self._audios.append(Audio._create(self, data, content_type, extension, part_name))

    @property
    def as_i_collection(self) -> list:
        return list(self._audios)

    @property
    def as_i_enumerable(self) -> Any:
        return iter(self._audios)

    # The overloads are declared on IAudioCollection: three of them take one
    # argument, which a repeated overload list here could not be checked against.
    def add_audio(self, *args, **kwargs) -> IAudio:
        """Adds a sound: a copy of another ``Audio``, the data of a stream (with
        or without a ``LoadingStreamBehavior``), or ``bytes``. Adding data the
        collection already holds returns the sound already there."""
        from .Audio import Audio
        from .LoadingStreamBehavior import LoadingStreamBehavior
        from ._internal.pptx.audio_utils import sniff_audio
        if kwargs:
            raise TypeError("add_audio() takes no keyword arguments")
        if len(args) == 1 and isinstance(args[0], Audio):
            data = args[0]._data
        elif len(args) == 1 and isinstance(args[0], (bytes, bytearray)):
            data = bytes(args[0])
        elif (len(args) in (1, 2) and hasattr(args[0], 'read')
              and (len(args) == 1 or isinstance(args[1], LoadingStreamBehavior))):
            data = args[0].read()
            if not isinstance(data, (bytes, bytearray)):
                raise TypeError("add_audio() needs a binary stream")
            data = bytes(data)
        else:
            raise TypeError("add_audio() takes an Audio, bytes, or a stream with an optional "
                            "LoadingStreamBehavior, not %s"
                            % ', '.join(type(a).__name__ for a in args))
        for existing in self._audios:
            if existing._data == data:
                return existing
        content_type, extension = sniff_audio(data)
        audio = Audio._create(self, data, content_type, extension, None)
        self._audios.append(audio)
        return audio

    def _store(self, audio: Audio) -> str:
        """Write ``audio`` into the package if it is not there yet; return its part name."""
        from ._internal.pptx.media_utils import store_media
        if audio._part_name is None:
            audio._part_name = store_media(self._package, audio._data, audio._extension,
                                           audio._content_type)
        return audio._part_name

    def __getitem__(self, index: int) -> Audio:
        return self._audios[index]

    def __len__(self) -> int:
        return len(self._audios)
