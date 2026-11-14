"""scripts/capture_public.py: which pages make up the public set."""

import capture_public


def test_the_public_set_is_eighty_pages_each_under_its_own_name() -> None:
    targets = capture_public.targets()
    assert len(targets) == 80
    assert [targets[0].id, targets[-1].id] == ["public-00", "public-79"]
    assert len({target.url for target in targets}) == 80
