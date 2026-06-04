"""Per-notice selection of which extracted items to save."""


def visible_indices_from_ui(ui: dict, fallback: list[int]) -> list[int]:
    stored = ui.get("visible_indices")
    if stored is not None:
        return [int(i) for i in stored]
    return list(fallback)


def selected_for_save(ui: dict, visible: list[int]) -> set[int]:
    if "selected_for_save" not in ui:
        return set(visible)
    return {int(i) for i in ui["selected_for_save"]} & set(visible)


def toggle_selection(ui: dict, item_idx: int, visible: list[int]) -> dict:
    ui = dict(ui)
    if "selected_for_save" not in ui:
        current = set(visible)
    else:
        current = {int(i) for i in ui["selected_for_save"]}
    if item_idx in current:
        current.discard(item_idx)
    else:
        current.add(item_idx)
    ui["selected_for_save"] = sorted(current)
    return ui


def select_all(ui: dict, visible: list[int]) -> dict:
    ui = dict(ui)
    ui["selected_for_save"] = list(visible)
    return ui


def select_none(ui: dict) -> dict:
    ui = dict(ui)
    ui["selected_for_save"] = []
    return ui


def sync_visible(ui: dict, visible: list[int], *, previous_visible: list[int] | None = None) -> dict:
    ui = dict(ui)
    ui["visible_indices"] = list(visible)
    visible_set = set(visible)

    if "selected_for_save" not in ui:
        ui["selected_for_save"] = list(visible)
        return ui

    prev_selected = {int(i) for i in ui["selected_for_save"]}

    if not prev_selected:
        # Empty list is intentional (Clear all) — do not re-select everything.
        if previous_visible is not None and ui_show_all_expanding(previous_visible, visible):
            ui["selected_for_save"] = list(visible)
        else:
            ui["selected_for_save"] = []
        return ui

    merged = prev_selected & visible_set
    if previous_visible is not None and ui_show_all_expanding(previous_visible, visible):
        merged |= visible_set
    ui["selected_for_save"] = sorted(merged)
    return ui


def ui_show_all_expanding(previous_visible: list[int], visible: list[int]) -> bool:
    return len(visible) > len(previous_visible) and set(previous_visible) < set(visible)
