"""Add exposed oMLX profiles 'think' and 'fast' on the DeepSeek model (request-time fields only)."""
from pathlib import Path
from omlx.model_settings import ModelSettingsManager
M = "DeepSeek-V4.1-Flash-1214-oQ4e-ngram-mtp"
m = ModelSettingsManager(Path.home() / ".omlx")
profiles = {
    "think": dict(display_name="DeepSeek V4.1 Flash - Think (max effort)",
                  settings={"enable_thinking": True,
                            "chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": "max"},
                            "forced_ct_kwargs": ["enable_thinking", "reasoning_effort"]}),
    "fast": dict(display_name="DeepSeek V4.1 Flash - Fast (no thinking)",
                 settings={"enable_thinking": False,
                           "chat_template_kwargs": {"enable_thinking": False},
                           "forced_ct_kwargs": ["enable_thinking"]}),
}
for name, p in profiles.items():
    if m.get_profile(M, name):
        m.delete_profile(M, name)
    m.save_profile(M, name, p["display_name"], None, p["settings"], expose_as_model=True, api_name=name)
for p in m.list_profiles(M):
    print(p["model_id"], "engine_fields=", p["has_engine_fields"], p["settings"])
