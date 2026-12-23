from __future__ import annotations
from typing import TYPE_CHECKING, Any, Optional, overload
from .IHyperlink import IHyperlink
from ._internal.strict_attributes import StrictAttributes

if TYPE_CHECKING:
    from .ISlide import ISlide


class Hyperlink(StrictAttributes, IHyperlink):
    """Represents a hyperlink."""

    @overload
    def __init__(self, url: Optional[str]) -> None:
        ...

    @overload
    def __init__(self, slide: ISlide) -> None:
        ...

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """
        Overloads:
        - Hyperlink(url): A link to a web page or another external target.
        - Hyperlink(slide): A link that jumps to a slide of the same presentation.
        """
        from .Slide import Slide

        names = [name for name in ('url', 'slide') if name in kwargs]
        unexpected = set(kwargs) - {'url', 'slide'}
        if unexpected:
            raise TypeError(f"Hyperlink() got an unexpected keyword argument '{sorted(unexpected)[0]}'")
        if len(args) + len(names) != 1:
            raise TypeError("Hyperlink() takes a URL or a slide")
        target = args[0] if args else kwargs[names[0]]

        self._external_url: Optional[str] = None
        self._target_slide: Optional[Slide] = None
        # The action a link without a target slide carries, such as
        # ppaction://noaction; kept so a link read from a file can be copied.
        self._action: Optional[str] = None
        if isinstance(target, Slide):
            self._target_slide = target
        elif target is None or isinstance(target, str):
            self._external_url = target
        else:
            raise TypeError(
                f"Hyperlink() takes a URL or a Slide, not {type(target).__name__}")
        self._tooltip: Optional[str] = None
        self._target_frame: Optional[str] = None
        # The link elements this object was written to or read from, with the
        # part holding each; a change to tooltip or target_frame is applied to
        # every one of them still in its part.
        self._bindings: list[tuple[Any, Any]] = []

    @classmethod
    def _no_action_link(cls) -> Hyperlink:
        """A link that targets a slide but names none: clicking it does nothing."""
        from ._internal.pptx.hyperlinks import NO_ACTION
        link = cls(None)
        link._action = NO_ACTION
        return link

    @property
    def external_url(self) -> Optional[str]:
        """Specifies the external URL If this property become not null then property TargetSlide become null. Read-only ."""
        return self._external_url

    @property
    def target_slide(self) -> Optional[ISlide]:
        """If the HyperlinkEx targets specific slide returns this slide. If the property become not null then property ExternalUrl become null. Read-only ."""
        return self._target_slide

    @property
    def target_frame(self) -> Optional[str]:
        """Returns the frame within the parent HTML frameset for the target of the parent hyperlink when one exists. Read/write ."""
        return self._target_frame

    @target_frame.setter
    def target_frame(self, value: Optional[str]) -> None:
        if value is not None and not isinstance(value, str):
            raise TypeError(f"target_frame must be a string, not {type(value).__name__}")
        self._target_frame = value
        self._update_bound('tgtFrame', value)

    @property
    def tooltip(self) -> Optional[str]:
        """Returns the string which may be surfaced in a user interface as associated with the parent hyperlink. Read/write ."""
        return self._tooltip

    @tooltip.setter
    def tooltip(self, value: Optional[str]) -> None:
        if value is not None and not isinstance(value, str):
            raise TypeError(f"tooltip must be a string, not {type(value).__name__}")
        self._tooltip = value
        self._update_bound('tooltip', value)

    def _bind(self, element: Any, part: Any) -> None:
        """Record that ``element`` in ``part`` carries this link."""
        self._bindings.append((element, part))

    def _update_bound(self, attribute: str, value: Optional[str]) -> None:
        from ._internal.pptx.hyperlinks import update_link_attribute
        self._bindings = [(element, part) for element, part in self._bindings
                          if update_link_attribute(element, part, attribute, value)]

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Hyperlink):
            return (self._external_url == other._external_url
                    and self._target_slide is other._target_slide
                    and self._action == other._action
                    and self._tooltip == other._tooltip
                    and self._target_frame == other._target_frame)
        if isinstance(other, str):
            return self._target_slide is None and self._external_url == other
        return NotImplemented

    def __hash__(self) -> int:
        # Only the parts that cannot change after construction: tooltip and
        # target_frame are settable.
        return hash((self._external_url, id(self._target_slide), self._action))

    def __repr__(self) -> str:
        if self._target_slide is not None:
            return 'Hyperlink(<slide %d>)' % self._target_slide.slide_number
        return 'Hyperlink(%r)' % self._external_url

    def __str__(self) -> str:
        return self._external_url or ''
