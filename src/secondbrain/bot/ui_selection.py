"""Per-notice selection of which extracted items to save."""


def visible_indices_from_ui(ui: dict, fallback: list[int]) -> list[int]:
    stored = ui.get("visible_indices")
    if stored is not None:
        return [int(i) for i in stored]
    return list(fallback)


def selected_for_save(ui: dict, visible: list[int]) -> set[int]:
    raw = ui.get("selected_for_save")
    if raw is None:
        return set(visible)
    chosen = {int(i) for i in raw}
    return chosen & set(visible)


def toggle_selection(ui: dict, item_idx: int, visible: list[int]) -> dict:
    ui = dict(ui)
    current = selected_for_save(ui, visible)
    if item_idx in current:
        current.remove(item_idx)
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


def sync_visible(ui: dict, visible: list[int]) -> dict:
    ui = dict(ui)
    ui["visible_indices"] = list(visible)
    prev = {int(i) for i in ui.get("selected_for_save", [])}
    if not prev:
        ui["selected_for_save"] = list(visible)
    else:
        ui["selected_for_save"] = sorted(prev & set(visible))
    return ui
