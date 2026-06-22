import logging
import sys

# ANSI color codes
RESET = "\033[0m"
BOLD = "\033[1m"

LEVEL_COLORS = {
    "DEBUG":    "\033[90m",   # dark gray
    "INFO":     "\033[32m",   # green
    "WARNING":  "\033[33m",   # yellow
    "ERROR":    "\033[31m",   # red
    "CRITICAL": "\033[35m",   # magenta
}

# One color per logger name
NODE_COLORS: dict[str, str] = {
    "main":                        "\033[97m",   # white
    "graph.nodes.data_parser":     "\033[36m",   # cyan
    "apis.aviationstack":          "\033[34m",   # blue
    "apis.opensky":                "\033[34m",   # blue
    "graph.router":                "\033[33m",   # yellow
    "graph.nodes.aviation":        "\033[34m",   # blue
    "graph.nodes.scoring":         "\033[32m",   # green
    "graph.nodes.insight_gen":     "\033[35m",   # magenta
}
DEFAULT_NODE_COLOR = "\033[37m"  # light gray


class ColorFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        level_color = LEVEL_COLORS.get(record.levelname, "")
        node_color = NODE_COLORS.get(record.name, DEFAULT_NODE_COLOR)

        time = self.formatTime(record, "%H:%M:%S")
        level = f"{level_color}[{record.levelname}]{RESET}"
        name = f"{node_color}{BOLD}{record.name}{RESET}"
        message = f"{node_color}{record.getMessage()}{RESET}"

        return f"{time} {level} {name} — {message}"


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(ColorFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        logger.propagate = False
    return logger
