from __future__ import annotations
from typing import overload, TYPE_CHECKING, Any

from .IVideoCollection import IVideoCollection
from ._internal.base_collection import BaseCollection

if TYPE_CHECKING:
    from .IVideo import IVideo
    from .Video import Video
    from ._internal.opc import OpcPackage


class VideoCollection(BaseCollection, IVideoCollection):
    """Represents a collection of Video objects."""

    def _init_internal(self, package: OpcPackage) -> None:
        """Collect the videos the package already holds: its parts of a video content type."""
        from .Video import Video
        from ._internal.pptx.media_utils import media_parts
        self._package = package
        self._videos: list[Video] = []
        for part_name, content_type, data in media_parts(package, 'video/'):
            extension = part_name.rsplit('.', 1)[-1] if '.' in part_name else ''
            self._videos.append(Video._create(self, data, content_type, extension, part_name))

    @property
    def as_i_collection(self) -> list:
        return list(self._videos)

    @property
    def as_i_enumerable(self) -> Any:
        return iter(self._videos)

    @overload
    def add_video(self, video) -> IVideo:
        ...

    @overload
    def add_video(self, stream, loading_stream_behavior) -> IVideo:
        ...

    @overload
    def add_video(self, video_data) -> IVideo:
        ...

    def add_video(self, *args, **kwargs) -> IVideo:
        """Adds a video: a copy of another ``Video``, the data of a stream read
        with a ``LoadingStreamBehavior``, or ``bytes``. Adding data the
        collection already holds returns the video already there."""
        from .LoadingStreamBehavior import LoadingStreamBehavior
        from .Video import Video
        from ._internal.pptx.video_utils import sniff_video
        if kwargs:
            raise TypeError("add_video() takes no keyword arguments")
        if len(args) == 1 and isinstance(args[0], Video):
            data = args[0]._data
        elif len(args) == 1 and isinstance(args[0], (bytes, bytearray)):
            data = bytes(args[0])
        elif (len(args) == 2 and hasattr(args[0], 'read')
              and isinstance(args[1], LoadingStreamBehavior)):
            data = args[0].read()
            if not isinstance(data, (bytes, bytearray)):
                raise TypeError("add_video() needs a binary stream")
            data = bytes(data)
        else:
            raise TypeError("add_video() takes a Video, bytes, or a stream and a LoadingStreamBehavior, not %s"
                            % ', '.join(type(a).__name__ for a in args))
        for existing in self._videos:
            if existing._data == data:
                return existing
        content_type, extension = sniff_video(data)
        video = Video._create(self, data, content_type, extension, None)
        self._videos.append(video)
        return video

    def _store(self, video: Video) -> str:
        """Write ``video`` into the package if it is not there yet; return its part name."""
        from ._internal.pptx.media_utils import store_media
        if video._part_name is None:
            video._part_name = store_media(self._package, video._data, video._extension,
                                           video._content_type)
        return video._part_name

    def __getitem__(self, index: int) -> Video:
        return self._videos[index]

    def __len__(self) -> int:
        return len(self._videos)
