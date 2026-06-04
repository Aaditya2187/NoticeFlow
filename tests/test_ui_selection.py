from secondbrain.bot.ui_selection import (
    select_all,
    select_none,
    selected_for_save,
    sync_visible,
)


def test_clear_all_stays_empty_after_sync():
    ui = select_none({"show_all": True, "visible_indices": [0, 1, 2]})
    ui = sync_visible(ui, [0, 1, 2], previous_visible=[0, 1, 2])
    assert ui["selected_for_save"] == []
    assert selected_for_save(ui, [0, 1, 2]) == set()


def test_select_all_after_sync():
    ui = select_all({}, [0, 1, 2])
    ui = sync_visible(ui, [0, 1, 2])
    assert set(ui["selected_for_save"]) == {0, 1, 2}
    assert selected_for_save(ui, [0, 1, 2]) == {0, 1, 2}


def test_first_sync_defaults_to_all_visible():
    ui = sync_visible({}, [0, 1])
    assert set(ui["selected_for_save"]) == {0, 1}
