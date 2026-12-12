"""One JSON record per event for local capture and service log collectors."""

import logging

logger = logging.getLogger("astroagents.trace")
logger.setLevel(logging.INFO)
logger.propagate = False
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())
