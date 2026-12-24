from __future__ import annotations
import re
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
        from ._internal.opc import ContentTypesManager
        self._package = package
        self._videos: list[Video] = []
        content_types = ContentTypesManager(package)
        for part_name in sorted(package.get_part_names(), key=_media_order):
            content_type = content_types.get_content_type(part_name) or ''
            if part_name.startswith('ppt/media/') and content_type.startswith('video/'):
                data = package.get_part(part_name) or b''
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
        from ._internal.opc import ContentTypesManager
        if video._part_name is None:
            used = set()
            for part_name in self._package.get_part_names():
                match = re.match(r'ppt/media/media(\d+)\.', part_name)
                if match:
                    used.add(int(match.group(1)))
            number = 1
            while number in used:
                number += 1
            video._part_name = 'ppt/media/media%d.%s' % (number, video._extension)
            self._package.set_part(video._part_name, video._data)
            content_types = ContentTypesManager(self._package)
            if content_types.get_content_type(video._part_name) is None:
                content_types._add_default_extension(video._extension, video._content_type)
                content_types.save()
        return video._part_name

    def __getitem__(self, index: int) -> Video:
        return self._videos[index]

    def __len__(self) -> int:
        return len(self._videos)


def _media_order(part_name: str) -> tuple[str, int]:
    """Sort media1, media2, ..., media10 by number."""
    match = re.match(r'(.*?)(\d+)\.[^.]*$', part_name)
    return (match.group(1), int(match.group(2))) if match else (part_name, 0)
