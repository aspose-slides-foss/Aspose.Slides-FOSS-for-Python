from __future__ import annotations
from typing import TYPE_CHECKING, Optional

import lxml.etree as ET

from .PictureFrame import PictureFrame
from .IVideoFrame import IVideoFrame
from ._internal.pptx.constants import NS

if TYPE_CHECKING:
    from .IPictureFrame import IPictureFrame
    from .IVideo import IVideo
    from .Video import Video


class VideoFrame(PictureFrame, IVideoFrame):
    """Represents a video clip on a slide.

    The picture shown before the video plays is the frame's picture: set it
    through ``picture_format.picture.image``.
    """

    def _nv_pr(self) -> Optional[ET._Element]:
        if self._xml_element is None:
            return None
        return self._xml_element.find(f'{NS.P}nvPicPr/{NS.P}nvPr')

    @property
    def embedded_video(self) -> Optional[IVideo]:
        """Returns or sets embedded video object. Read/write .

        None for a video linked to a file outside the presentation.
        """
        from ._internal.pptx.media_utils import media_part_name
        nv_pr = self._nv_pr()
        if nv_pr is None or self._slide_part is None:
            return None
        part_name = media_part_name(self._slide_part, nv_pr, 'video')
        if part_name is None:
            return None
        for video in self.presentation.videos.as_i_collection:
            if video._part_name == part_name:
                return video
        return None

    @embedded_video.setter
    def embedded_video(self, value: IVideo) -> None:
        from ._internal.pptx.media_utils import link_media
        nv_pr = self._nv_pr()
        if nv_pr is None or self._slide_part is None:
            raise RuntimeError('Video frame has no XML element')
        video = _video_of(self.presentation, value)
        link_media(self._slide_part, nv_pr, video._collection._store(video), 'video')
        self._slide_part.save()

    @property
    def as_i_picture_frame(self) -> IPictureFrame:
        """Allows to get base IPictureFrame interface. Read-only ."""
        return self


def _video_of(presentation, value: object) -> Video:
    """``value`` as a video of ``presentation``, or the error the API raises for it."""
    from .Video import Video
    if not isinstance(value, Video):
        raise TypeError('video must be a Video from presentation.videos, not %s' % type(value).__name__)
    if value._collection is not presentation.videos:
        raise RuntimeError("Can't assign a Video object of another presentation; "
                           'add it to this one with presentation.videos.add_video(video)')
    return value
