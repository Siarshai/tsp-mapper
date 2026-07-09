# tsp_mapper package
import logging

# Library best practice: attach a NullHandler so callers control output.
logging.getLogger(__name__).addHandler(logging.NullHandler())


def setup_logging(level: str = "INFO") -> None:
    """Configure root logging for the TSP Mapper application.

    Parameters
    ----------
    level:
        Log level name (e.g. ``"DEBUG"``, ``"INFO"``, ``"WARNING"``).
        Case-insensitive.
    """
    numeric = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
