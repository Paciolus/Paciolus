"""What statistical sampling records about its methodology."""

from __future__ import annotations

import sampling_engine as sampling
from shared import audit_figure_registry as figures
from shared.methodology_common import AMOUNT, SHARE
from shared.methodology_record import MethodologySpec, constant, fixed, setting
from tools_registry import BatteryTest

PARAMETERS = "Sampling parameters"


def _by_level(factor) -> str:  # type: ignore[no-untyped-def]
    return "; ".join(f"{level:.0%} {factor(level):g}" for level in figures.supported_confidence_levels())


STATISTICAL_SAMPLING_METHODOLOGY = MethodologySpec(
    tool="statistical_sampling",
    prefix="SS",
    config_cls=sampling.SamplingRun,
    standards=("ISA 530", "AS 2315", "AU-C 530", "AICPA Audit Sampling Guide"),
    logic_sources=(
        "sampling_engine.py",
        "shared/audit_figure_registry.py",
        "shared/monetary.py",
        "shared/parsing_helpers.py",
    ),
    battery=(
        BatteryTest(sampling.DESIGN_STEP, "Sample design and selection", "statistical"),
        BatteryTest(sampling.EVALUATION_STEP, "Sample evaluation", "statistical"),
    ),
    groups=(PARAMETERS,),
    run_inputs=frozenset({"population_value", "sample_size", "sampling_interval", "high_value_total"}),
    settings=(
        setting("method", PARAMETERS, "Method: mus is monetary unit sampling, random is simple random", "method"),
        setting("confidence_level", PARAMETERS, "Confidence level", SHARE),
        setting("tolerable_misstatement", PARAMETERS, "Tolerable misstatement", AMOUNT),
        setting("expected_misstatement", PARAMETERS, "Expected misstatement", AMOUNT),
        setting("stratification_threshold", PARAMETERS, "Every item selected from", AMOUNT),
        setting("sample_size_override", sampling.DESIGN_STEP, "Sample size entered for random selection", "items"),
        setting("population_value", sampling.EVALUATION_STEP, "Population value", AMOUNT),
        setting("sample_size", sampling.EVALUATION_STEP, "Sample size", "items"),
        setting("sampling_interval", sampling.EVALUATION_STEP, "Sampling interval", AMOUNT),
        setting("high_value_total", sampling.EVALUATION_STEP, "Value of the items at or above the threshold", AMOUNT),
    ),
    fixed_rules=(
        fixed(
            "confidence_factors",
            PARAMETERS,
            "Confidence factor with no misstatement, by confidence level",
            "",
            lambda: _by_level(figures.reliability_factor),
        ),
        fixed(
            "expansion_factors",
            PARAMETERS,
            "Expansion factor of expected misstatement, by confidence level",
            "",
            lambda: _by_level(figures.expansion_factor),
        ),
        constant(
            "min_population",
            sampling.DESIGN_STEP,
            "Items other than zero, at least",
            "items",
            sampling,
            "MIN_POPULATION_SIZE",
        ),
        constant(
            "misstatement_below",
            sampling.EVALUATION_STEP,
            "A difference is rounding below",
            AMOUNT,
            sampling,
            "MISSTATEMENT_BELOW",
        ),
        constant(
            "missing_audited",
            sampling.EVALUATION_STEP,
            "Warned when items without an audited amount are above",
            SHARE,
            sampling,
            "MISSING_AUDITED_THRESHOLD",
        ),
        fixed(
            "strata",
            sampling.EVALUATION_STEP,
            "Stratified sample",
            "",
            lambda: (
                "misstatements of items at or above the threshold are added as found; only those of the sampled "
                "items are projected, to the value of the items below the threshold"
            ),
        ),
        fixed(
            "conclusion",
            sampling.EVALUATION_STEP,
            "Result",
            "",
            lambda: (
                "fail when the upper limit of overstatements or of understatements exceeds tolerable misstatement; "
                "the two are not netted"
            ),
        ),
    ),
)
