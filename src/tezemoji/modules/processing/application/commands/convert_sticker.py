from __future__ import annotations

from dataclasses import dataclass

from tezemoji.modules.shared.cqrs import Command, CommandHandler
from tezemoji.modules.shared.dto.processing_dtos import ConversionResultDTO, StickerConversionDTO


@dataclass(frozen=True)
class ConvertStickerCommand(Command):
    dto: StickerConversionDTO


async def _no_progress(percent: int, fmt: str) -> None:
    """Awaited by convert_sticker_formats; this command reports no progress."""


class ConvertStickerHandler(CommandHandler[ConvertStickerCommand]):
    async def handle(self, command: ConvertStickerCommand) -> ConversionResultDTO:
        from tezemoji.modules.processing.application import processing_service

        dto = command.dto
        try:
            await processing_service.convert_sticker_formats(
                sticker_type=dto.sticker_type,
                raw_path=dto.raw_path,
                workspace=dto.workspace,
                sticker_id=dto.sticker_id,
                formats_to_do=list(dto.formats),
                progress_cb=_no_progress,
                quality=dto.quality,
            )
            return ConversionResultDTO(
                ok=True, sticker_id=dto.sticker_id, formats_done=list(dto.formats)
            )
        except Exception:
            return ConversionResultDTO(ok=False, sticker_id=dto.sticker_id, formats_done=[])
