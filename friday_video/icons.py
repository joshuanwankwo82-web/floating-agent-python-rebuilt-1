"""Video panel line icons -- re-exported from the shared media icon kit.

The single implementation for Friday's native media panels lives in
friday_media.icons; this shim keeps the Video panel's import surface
(from .icons import VideoIconBank, PanelImage) working unchanged, while
the raster code exists exactly once.
"""
from friday_media.icons import (  # noqa: F401 -- public re-exports
    MediaIconBank as VideoIconBank,
    PanelImage,
    _raster,
)
