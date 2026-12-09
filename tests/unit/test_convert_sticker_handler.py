from __future__ import annotations

import asyncio
import os
from pathlib import Path

from tezemoji.modules.processing.application.commands.convert_sticker import (
    ConvertStickerCommand,
    ConvertStickerHandler,
)
from tezemoji.modules.processing.infrastructure import processor
from tezemoji.modules.shared.dto.processing_dtos import StickerConversionDTO


async def test_convert_sticker_handler_converts_tgs_format(tmp_path: Path) -> None:
    raw = tmp_path / "raw.tgs"
    raw.write_bytes(b"tgs-bytes")
    dto = StickerConversionDTO(
        chat_id=1,
        msg_id=2,
        sticker_id="sticker-1",
        sticker_type="tgs",
        raw_path=str(raw),
        formats=["tgs"],
        workspace=str(tmp_path),
    )

    result = await ConvertStickerHandler().handle(ConvertStickerCommand(dto=dto))

    assert result.ok is True
    assert result.formats_done == ["tgs"]
    out = os.path.join(str(tmp_path), processor.get_branded_filename("sticker-1", "tgs"))
    copied = await asyncio.to_thread(Path(out).read_bytes)
    assert copied == b"tgs-bytes"
