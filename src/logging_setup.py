"""Konfigurácia logovania pre CLI, GUI aj súborový log."""

from __future__ import annotations

import logging
import os
import queue

from src.config import CFG


class QueueLogHandler(logging.Handler):
    """Preposiela záznamy z modulu logging bezpečne do fronty pre GUI."""

    def __init__(self, ui_queue: queue.Queue) -> None:
        super().__init__()
        self.ui_queue = ui_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            self.ui_queue.put(("log", (record.levelname, msg)))
        except Exception:
            pass


def configure_console_logging(level: int = logging.INFO) -> logging.Logger:
    """Nastaví konzolový logger pre CLI režim."""
    logger = logging.getLogger()
    detach_file_logging()
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(logging.Formatter(CFG.LOG_FORMAT, datefmt=CFG.LOG_DATE_FORMAT))
    logger.addHandler(console_handler)
    return logger


def configure_gui_logging(ui_queue: queue.Queue, level: int = logging.INFO) -> logging.Logger:
    """Nastaví logger napojený na GUI frontu."""
    logger = logging.getLogger()
    detach_file_logging()
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG)

    q_handler = QueueLogHandler(ui_queue)
    q_handler.setLevel(level)
    q_handler.setFormatter(logging.Formatter(CFG.LOG_FORMAT, datefmt=CFG.GUI_LOG_DATE_FORMAT))
    logger.addHandler(q_handler)
    return logger


def attach_file_logging(download_folder: str) -> str:
    """Pripojí súborový logger pre aktuálny priečinok sťahovania a vráti cestu k logu."""
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    detach_file_logging()

    os.makedirs(download_folder, exist_ok=True)
    log_path = os.path.join(download_folder, CFG.LOG_FILENAME)
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(CFG.LOG_FORMAT, datefmt=CFG.LOG_DATE_FORMAT))
    root_logger.addHandler(file_handler)
    return log_path


def detach_file_logging() -> None:
    """Bezpečne odpojí a zatvorí všetky súborové handlery (dôležité na Windows pred mazaním)."""
    root_logger = logging.getLogger()
    for handler in list(root_logger.handlers):
        if isinstance(handler, logging.FileHandler):
            root_logger.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                pass
