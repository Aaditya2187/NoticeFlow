from __future__ import annotations

from dataclasses import dataclass

from secondbrain.db.models.user import User
from secondbrain.domain.user_profile import get_tailor
from secondbrain.extraction.display import actionable_indices
from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


@dataclass
class PersonalizationContext:
    group: str | None
    show_all: bool = True
    has_profile: bool = False


@dataclass
class PersonalizationDecision:
    indices: list[int]
    hidden_count: int
    reason: str | None = None
    needs_group_for_notice: bool = False
    profile_filtered: bool = False


def ui_show_all(ui: dict | None) -> bool:
    """Read show-all flag from review-card UI state (default: show everything)."""
    if not ui:
        return True
    if "show_all" not in ui:
        return True
    return bool(ui["show_all"])


def build_context(
    user: User,
    *,
    override_group: str | None = None,
    show_all: bool | None = None,
    ui: dict | None = None,
) -> PersonalizationContext:
    group = (override_group or "").strip() or None
    if show_all is None:
        show_all = ui_show_all(ui)
    return PersonalizationContext(
        group=group,
        show_all=show_all,
        has_profile=get_tailor(user).is_configured(),
    )


def notice_has_group_split(result: ExtractionResultV1) -> bool:
    for item in result.items:
        if item.audience_groups:
            return True
    return False


def profile_filter_available(result: ExtractionResultV1, has_profile: bool) -> bool:
    """True when /tailor filtering would hide at least one dated event."""
    if not has_profile or not result.items:
        return False
    base = actionable_indices(result)
    return any(not result.items[i].for_user for i in base)


def choose_indices(
    result: ExtractionResultV1, ctx: PersonalizationContext
) -> PersonalizationDecision:
    all_idx = actionable_indices(result)
    total = len(result.items)
    if not all_idx:
        return PersonalizationDecision(indices=[], hidden_count=0)

    if ctx.show_all:
        return PersonalizationDecision(indices=all_idx, hidden_count=total - len(all_idx))

    if notice_has_group_split(result) and not ctx.group:
        return PersonalizationDecision(
            indices=all_idx,
            hidden_count=total - len(all_idx),
            needs_group_for_notice=True,
        )

    selected = list(all_idx)
    profile_filtered = False

    if ctx.has_profile:
        not_for_user = [i for i in selected if not result.items[i].for_user]
        if not_for_user:
            selected = [i for i in selected if result.items[i].for_user]
            profile_filtered = True

    if ctx.group:
        selected = [i for i in selected if _matches_group(result.items[i], ctx.group)]

    if selected and len(selected) < len(all_idx):
        reason = None
        if profile_filtered and ctx.group:
            reason = f"Matched your profile · group {ctx.group}"
        elif profile_filtered:
            reason = "Matched your /tailor profile"
        elif ctx.group:
            reason = f"Group {ctx.group}"
        return PersonalizationDecision(
            indices=selected,
            hidden_count=len(all_idx) - len(selected),
            reason=reason,
            profile_filtered=profile_filtered,
        )

    return PersonalizationDecision(indices=all_idx, hidden_count=total - len(all_idx))


def _matches_group(item: ExtractionItemV1, group: str) -> bool:
    item_groups = {v.strip().lower() for v in item.audience_groups if v.strip()}
    if not item_groups:
        return True
    return group.lower() in item_groups
