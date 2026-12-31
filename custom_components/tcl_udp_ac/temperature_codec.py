"""Temperature encoding helpers for TCL legacy protocol."""

from __future__ import annotations


class LegacyTemperatureCodec:
    """Encode Home Assistant Celsius values into legacy setTemp/degreeH fields."""

    MIN_CELSIUS = 16.0
    MAX_CELSIUS = 31.0
    # Integer Fahrenheit plus the half-Celsius flag can report a nominal
    # half-degree target up to 0.2 C away after decoding to one decimal place.
    REPORT_TOLERANCE_C = 0.25
    # Legacy cloud echoes (e.g. device 2743138 / d5Vvdz7VpPWEXmcm) can stay
    # snapped on a 1 F (~0.56 C) grid (25.0 -> 25.6, 24.0 -> 24.4, 29.5 -> 29.0).
    LEGACY_STATUS_CONFIRM_TOLERANCE_C = 0.6

    @classmethod
    def normalize(cls, temp_c: float | None, *, fallback_celsius: float) -> float:
        """Return the nominal half-degree setpoint represented by a command."""
        target = float(temp_c) if cls.is_valid_celsius(temp_c) else fallback_celsius
        return round(target * 2) / 2

    @staticmethod
    def fahrenheit_to_celsius(temp_f: float) -> float:
        """Convert Fahrenheit-style protocol temperature to Celsius."""
        return (temp_f - 32.0) / 1.8

    @staticmethod
    def celsius_to_fahrenheit(temp_c: float) -> float:
        """Convert Celsius to Fahrenheit-style protocol temperature."""
        return temp_c * 1.8 + 32.0

    @classmethod
    def is_valid_celsius(cls, temp_c: float | None) -> bool:
        """Return true when the target is valid for TCL AC controls."""
        if temp_c is None:
            return False
        return cls.MIN_CELSIUS <= float(temp_c) <= cls.MAX_CELSIUS

    @classmethod
    def encode(
        cls, temp_c: float | None, *, fallback_celsius: float
    ) -> tuple[str, str]:
        """Encode a Celsius target, using fallback when target is missing/invalid."""
        target = float(temp_c) if cls.is_valid_celsius(temp_c) else fallback_celsius
        desired_c_rounded = round(target * 2) / 2
        base_f = round(cls.celsius_to_fahrenheit(target))

        best: tuple[float, int, float, float, int, int] | None = None
        for f_int in range(base_f - 3, base_f + 4):
            for degree_half in (0, 1):
                c_val = cls.fahrenheit_to_celsius(f_int) + 0.5 * degree_half
                c_rounded = round(c_val * 2) / 2
                diff = abs(c_rounded - desired_c_rounded)
                diff_raw = abs(c_val - target)
                # Prefer native integer Fahrenheit (degreeH=0) when it represents
                # the requested half-degree target within device reporting tolerance,
                # because some legacy AC units ignore degreeH=1 on whole-degree writes.
                prefer_no_half = (
                    0
                    if (
                        degree_half == 0
                        and diff == 0.0
                        and diff_raw <= cls.REPORT_TOLERANCE_C
                    )
                    else 1
                )
                diff_f = abs(f_int - cls.celsius_to_fahrenheit(target))
                candidate = (diff, prefer_no_half, diff_raw, diff_f, f_int, degree_half)
                if best is None or candidate < best:
                    best = candidate

        if best is None:
            return str(round(cls.celsius_to_fahrenheit(target))), "0"
        return str(best[4]), str(best[5])
