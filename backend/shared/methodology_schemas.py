"""The methodology record on the wire (Sprint 1088): in the analysis response and in the export request."""

from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from shared.methodology_record import MethodologyRecord, record_for_rerun

ShortText = Annotated[str, StringConstraints(max_length=200)]
LongText = Annotated[str, StringConstraints(max_length=2000)]
MethodologyValue = bool | int | float | LongText | list[float] | list[ShortText]


class MethodologyParameterModel(BaseModel):
    """One effective setting (``adjustable``) or fixed rule."""

    model_config = ConfigDict(extra="ignore")

    key: ShortText
    test_key: ShortText
    name: ShortText
    value: MethodologyValue
    default: MethodologyValue
    unit: ShortText = ""
    source: Literal["default", "user_set"]
    adjustable: bool


class MethodologyTestModel(BaseModel):
    """One test of the battery and whether it ran."""

    model_config = ConfigDict(extra="ignore")

    key: ShortText
    name: ShortText
    status: Literal["ran", "skipped", "unavailable"]
    reason: LongText = ""


class MethodologyStandardModel(BaseModel):
    """One cited standard, as backend/standards_registry.py gave it when the analysis ran."""

    model_config = ConfigDict(extra="ignore")

    code: ShortText
    title: LongText
    edition: ShortText = ""
    applicability: LongText = ""


class MethodologyRecordModel(BaseModel):
    """What the analysis applied. Built once by the engine; the exports print it as sent."""

    model_config = ConfigDict(extra="ignore")

    tool: ShortText
    tool_name: ShortText
    methodology_version: ShortText
    app_version: ShortText
    run_at_utc: ShortText
    parameters: list[MethodologyParameterModel] = Field(max_length=500)
    tests: list[MethodologyTestModel] = Field(max_length=100)
    standards: list[MethodologyStandardModel] = Field(max_length=50)


class MethodologyCarrier(BaseModel):
    """Mixin for an export model whose analysis returns a methodology record."""

    methodology: Optional[MethodologyRecordModel] = None

    def record_for(self, rerun: Optional[MethodologyRecord]) -> Optional[dict[str, Any]]:
        """The record to print when the export runs the engine again (see ``record_for_rerun``)."""
        return record_for_rerun(self.methodology.model_dump() if self.methodology is not None else None, rerun)
