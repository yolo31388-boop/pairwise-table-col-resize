import pytest
import web.colresize as mod

CASES = [
    ("tcr_live_width", (1,)),
    ("tcr_persist_settings", (1,)),
    ("tcr_content_min", (1,)),
    ("tcr_fixed_sync", (1,)),
    ("tcr_double_measure", (1,)),
    ("tcr_container_recalc", (1,)),
    ("load_colresize", (1,)),
    ("build_colresize", (1,)),
    ("render_colresize", (1,)),
    ("validate_colresize", (1,)),
    ("metrics_colresize", (1,)),
    ("audit_colresize", (1,)),
    ("fallback_colresize", (1,)),
    ("determinism_colresize", (1,)),
    ("replay_colresize", (1,)),
]

@pytest.mark.parametrize("fn_name,args", CASES)
def test_contract(fn_name, args):
    fn = getattr(mod, fn_name)
    assert fn(*args) is not None
