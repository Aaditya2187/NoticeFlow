"""Which extracted items are shown on review cards."""

from secondbrain.extraction.schemas_v1 import ExtractionItemV1, ExtractionResultV1


def item_has_datetime(item: ExtractionItemV1) -> bool:
    if item.ends_at or item.starts_at:
        return True
    if item.ends_at_resolution and item.ends_at_resolution.recommended:
        return True
    return False


def actionable_indices(result: ExtractionResultV1) -> list[int]:
    indices = [
        i
        for i, item in enumerate(result.items)
        if item.kind != "info_only" and item_has_datetime(item)
    ]
    return indices if indices else list(range(len(result.items)))
