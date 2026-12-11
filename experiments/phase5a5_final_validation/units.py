"""Power unit conversions. `render.render_power` and PowerTutor return mW per pixel (see Phase 5A4 erratum)."""


def mw_to_uw(mw_per_pixel):
    """mW/px -> µW/px (x 1000). Phase 5A2/5A3 reports printed mW/px x 10^6 (nW/px) under a µW label."""
    return mw_per_pixel * 1_000.0


def legacy_label_to_uw(printed_value):
    """Convert a Phase 5A2/5A3 printed 'µW/px' number (actually nW/px) to µW/px."""
    return printed_value / 1_000.0
