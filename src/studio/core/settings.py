"""Everything read from the environment, in one place. Secrets stop here: nothing else reads .env or prints these."""
import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    root: Path = ROOT
    channels_dir: Path = ROOT / "channels"
    data_dir: Path = ROOT / "data"
    secrets_dir: Path = ROOT / "secrets"
    gemini_key: str = ""
    gemini_key2: str = ""  # a second Google project: read when the first key is out of quota
    gemini_more: tuple[str, ...] = ()  # GEMINI_API_KEY_3 to _9: more projects, each with its own daily allowance

    @property
    def gemini_keys(self) -> list[str]:
        return [k for k in (self.gemini_key, self.gemini_key2, *self.gemini_more) if k]
    youtube_key: str = ""
    groq_key: str = ""  # free text models outside Google: each is one more daily allowance, used when Gemini's runs out
    cerebras_key: str = ""
    mistral_key: str = ""
    openrouter_key: str = ""
    pixabay_key: str = ""
    cf_account: str = ""
    cf_token: str = ""
    telegram_token: str = ""
    telegram_chat: str = ""
    hf_token: str = ""
    dash_password: str = ""
    modal_profile: str = "riaznur96"
    monthly_modal_usd: float = 30.0
    modal_stop_frac: float = 0.8
    cf_daily_neurons: int = 9000
    heavy: bool = False  # this machine may render; on the VPS only the capped producer service does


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


def load(path: str | Path | None = None) -> Settings:
    env = {**_parse_env(Path(path or os.environ.get("STUDIO_ENV", ROOT / ".env"))),
           **{k: v for k, v in os.environ.items() if k.startswith(("STUDIO_", "CF_", "GEMINI_", "YOUTUBE_", "GROQ_", "CEREBRAS_", "MISTRAL_", "OPENROUTER_"))}}
    g = env.get
    root = Path(g("STUDIO_ROOT", ROOT))
    return Settings(
        root=root,
        channels_dir=Path(g("STUDIO_CHANNELS", root / "channels")),
        data_dir=Path(g("STUDIO_DATA", root / "data")),
        secrets_dir=Path(g("STUDIO_SECRETS", root / "secrets")),
        gemini_key=g("GEMINI_API_KEY", ""),
        gemini_key2=g("GEMINI_API_KEY_2", ""),
        gemini_more=tuple(k for k in (g(f"GEMINI_API_KEY_{i}", "") for i in range(3, 10)) if k),
        youtube_key=g("YOUTUBE_API_KEY", ""),
        groq_key=g("GROQ_API_KEY", ""),
        cerebras_key=g("CEREBRAS_API_KEY", ""),
        mistral_key=g("MISTRAL_API_KEY", ""),
        openrouter_key=g("OPENROUTER_API_KEY", ""),
        pixabay_key=g("PIXABAY_API_KEY", ""),
        cf_account=g("CF_ACCOUNT_ID", ""),
        cf_token=g("CF_API_TOKEN", ""),
        telegram_token=g("TELEGRAM_TOKEN", ""),
        telegram_chat=g("TELEGRAM_CHAT", ""),
        hf_token=g("HF_TOKEN", ""),
        dash_password=g("STUDIO_DASH_PASSWORD", ""),
        modal_profile=g("MODAL_PROFILE", "riaznur96"),
        monthly_modal_usd=float(g("STUDIO_MODAL_MONTHLY_USD", "30")),
        cf_daily_neurons=int(g("STUDIO_CF_DAILY_NEURONS", "9000")),
        heavy=g("STUDIO_HEAVY", "0").lower() in ("1", "true", "yes"),
    )
