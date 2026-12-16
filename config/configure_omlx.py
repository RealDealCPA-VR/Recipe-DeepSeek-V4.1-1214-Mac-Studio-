"""Write oMLX global + per-model settings for DeepSeek-V4.1-Flash-1214 (idempotent)."""
import secrets, sys
from pathlib import Path
from omlx.settings import GlobalSettings
from omlx.model_settings import ModelSettingsManager, ModelSettings

HOME = Path.home()
keyfile = HOME / "ai/secrets/omlx_api_key"
keyfile.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
if not keyfile.exists():
    keyfile.write_text("sk-omlx-" + secrets.token_urlsafe(32) + "\n")
    keyfile.chmod(0o600)
api_key = keyfile.read_text().strip()

g = GlobalSettings.load() if hasattr(GlobalSettings, "load") else GlobalSettings()
g.server.host = "127.0.0.1"          # loopback only; Tailscale Serve fronts it
g.server.port = 8000
g.model.model_dirs = [str(HOME / "ai/models")]
g.huggingface.hf_cache_enabled = False
g.auth.api_key = api_key
g.auth.skip_api_key_verification = False
g.auth.allow_unauthenticated_inference = False
g.scheduler.max_concurrent_requests = int(sys.argv[1]) if len(sys.argv) > 1 else 32  # tuned: see README concurrency table
g.scheduler.chunked_prefill = True
g.scheduler.concurrent_priority = "balanced"
g.scheduler.prefill_priority = "context"
g.cache.enabled = True
g.cache.ssd_cache_dir = str(HOME / ".omlx/cache")
g.cache.ssd_cache_max_size = "400GB"
g.sampling.max_tokens = 131072
g.sampling.temperature = 1.0
g.sampling.top_p = 1.0
g.save()

m = ModelSettingsManager(g.base_path)
ms = ModelSettings(
    model_alias="deepseek-v4.1-flash",
    display_name="DeepSeek V4.1 Flash 1214 (oQ4e, native FP4/FP8)",
    is_pinned=True, is_default=True,
    deepseek_v41_engram_ssd_offload=True,
    mtp_enabled=True,
    temperature=1.0, top_p=1.0,
    max_context_window=int(sys.argv[2]) if len(sys.argv) > 2 else None,
)
m.set_settings("DeepSeek-V4.1-Flash-1214-oQ4e-ngram-mtp", ms)
(g.base_path / "settings.json").chmod(0o600)
print("ok", g.base_path)
