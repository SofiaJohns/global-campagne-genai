"""
Track API usage per session and estimate remaining quota (free tier).
"""
from dataclasses import dataclass, field

# Free tier limits
_LLM_DAILY_LIMIT = 1500       # gemini-flash-lite: 1500 req/day
_VIDEO_DAILY_LIMIT = 2        # Veo3 free tier estimate


@dataclass
class QuotaState:
    llm_calls: int = 0
    llm_tokens: int = 0
    image_calls: int = 0
    image_source: str = "none"   # "imagen4" | "diffusers_mps" | "none"
    video_calls: int = 0

    def llm_pct_remaining(self) -> int:
        used = min(self.llm_calls, _LLM_DAILY_LIMIT)
        return max(0, round((1 - used / _LLM_DAILY_LIMIT) * 100))

    def image_label(self) -> str:
        if self.image_source == "diffusers_mps":
            return "Local MPS"
        if self.image_source == "imagen4":
            return "Imagen 4"
        return "Non disponible"

    def image_pct(self) -> int:
        if self.image_source == "diffusers_mps":
            return 100
        return 0

    def video_pct_remaining(self) -> int:
        used = min(self.video_calls, _VIDEO_DAILY_LIMIT)
        return max(0, round((1 - used / _VIDEO_DAILY_LIMIT) * 100))

    def to_dict(self) -> dict:
        return {
            "llm": {
                "calls": self.llm_calls,
                "limit": _LLM_DAILY_LIMIT,
                "pct_remaining": self.llm_pct_remaining(),
                "label": "gemini-flash-lite",
                "remaining": max(0, _LLM_DAILY_LIMIT - self.llm_calls),
            },
            "image": {
                "calls": self.image_calls,
                "pct": self.image_pct(),
                "label": self.image_label(),
                "source": self.image_source,
            },
            "video": {
                "calls": self.video_calls,
                "limit": _VIDEO_DAILY_LIMIT,
                "pct_remaining": self.video_pct_remaining(),
                "remaining": max(0, _VIDEO_DAILY_LIMIT - self.video_calls),
                "label": "Veo3",
            },
        }
