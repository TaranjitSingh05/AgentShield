"""Protected file reader and a demo agent that only sees scan-approved text."""

from agent.secure_read import secure_read
from agent.summarizer import SummarizerAgent

__all__ = ["SummarizerAgent", "secure_read"]
