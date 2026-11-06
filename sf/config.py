import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    modal_profile: str = "riaznur96"
    cf_account: str = ""
    cf_token: str = ""
    gemini_key: str = ""
    gemini_key2: str = ""  # the retired channel's project: read when the first key is out of quota
    youtube_key: str = ""
    telegram_token: str = ""
    telegram_chat: str = ""
    data_dir: Path = Path("data")
    monthly_modal_usd: float = 30.0
    modal_stop_frac: float = 0.8
    modal_fixed_usd: float = 6.5  # ~70 GB of model weights at $0.09/GB-month, plus egress
    cf_daily_neurons: int = 9000
    audited: bool = False
    dash_password: str = ""
    require_gemini: bool = False  # production: don't start videos on the small Cloudflare LLM quota alone


def _parse_env(path: Path) -> dict[str, str]:
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip("'\"")
    return out


def load(path: str | Path = ".env") -> Config:
    env = {**_parse_env(Path(path)), **{k: v for k, v in os.environ.items() if k.startswith(("SF_", "CF_"))}}
    g = env.get
    return Config(
        modal_profile=g("MODAL_PROFILE", "riaznur96"),
        cf_account=g("CF_ACCOUNT_ID", ""),
        cf_token=g("CF_API_TOKEN", ""),
        gemini_key=g("GEMINI_API_KEY", ""),
        gemini_key2=g("GEMINI_API_KEY_2", ""),
        youtube_key=g("YOUTUBE_API_KEY", ""),
        telegram_token=g("TELEGRAM_TOKEN", ""),
        telegram_chat=g("TELEGRAM_CHAT", ""),
        data_dir=Path(g("SF_DATA_DIR", "data")),
        monthly_modal_usd=float(g("SF_MODAL_MONTHLY_USD", "30")),
        modal_fixed_usd=float(g("SF_MODAL_FIXED_USD", "6.5")),
        cf_daily_neurons=int(g("SF_CF_DAILY_NEURONS", "9000")),
        audited=g("SF_AUDITED", "0").lower() in ("1", "true", "yes"),
        dash_password=g("SF_DASH_PASSWORD", ""),
        require_gemini=g("SF_REQUIRE_GEMINI", "1").lower() in ("1", "true", "yes"),
    )
