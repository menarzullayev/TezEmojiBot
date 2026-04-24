from __future__ import annotations


class CeleryTaskQueueAdapter:
    """Wraps Celery task dispatch calls behind the ITaskQueue port.

    Imports are deferred to method bodies to avoid circular dependencies
    between infrastructure.queue and runtime.tasks.
    """

    def enqueue_sticker(
        self,
        chat_id: int,
        msg_id: int,
        sticker_type: str,
        raw_path: str,
        formats: list[str],
        sticker_id: str,
        workspace: str,
        lang: str,
        set_name: str | None,
        show_reselect: bool,
        quality: str,
        idem_key: str,
    ) -> None:
        from tezemoji.runtime.tasks import process_sticker_task
        process_sticker_task.delay(
            chat_id, msg_id, sticker_type, raw_path, formats,
            sticker_id, workspace, lang, set_name, show_reselect, quality, idem_key,
        )

    def enqueue_video(
        self,
        chat_id: int,
        msg_id: int,
        raw_path: str,
        workspace: str,
        lang: str,
    ) -> None:
        from tezemoji.runtime.tasks import process_video_to_webm_task
        process_video_to_webm_task.delay(chat_id, msg_id, raw_path, workspace, lang)
