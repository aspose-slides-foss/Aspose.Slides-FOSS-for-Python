from __future__ import annotations
from enum import Enum


class LoadingStreamBehavior(Enum):
    """The passed to a method is considered as a Binary Large Object (BLOB) (see description). Values of this enumeration identify how the should be treated when it passed to the method. Depending on the requirements, different decisions could be made to provide the most efficient behavior.

    The stream is read to its end when it is passed, whichever value is given.
    """
    READ_STREAM_AND_RELEASE = 'ReadStreamAndRelease'  # The stream will be read to the end and then released - i.e. it will be guaranteed that this stream will not be used by instance in the future. It can be closed by the client code or used in any other way.
    KEEP_LOCKED = 'KeepLocked'  # The stream will be locked inside the object, i.e. the ownership of the stream will be transferred. The object will be responsible to correctly dispose the stream when this object will be disposed itself.
