import json
from pathlib import Path

import pytest


def test_review_accounts_for_every_proposal_and_frame(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from grounding_dino_review import review_stats

    proposals = tmp_path / "suggestions.json"
    proposals.write_text(
        json.dumps(
            {"frames": [{"frame": "a.jpg", "boxes": [{}, {}, {}]}, {"frame": "b.jpg", "boxes": []}]}
        )
    )
    review = tmp_path / "review.csv"
    header = "frame,suggested,accepted,corrected,discarded,added,seconds\n"
    first = "a.jpg,3,1,1,1,0,12\n"
    review.write_text(header + first)
    with pytest.raises(ValueError, match="todos os quadros"):
        review_stats(proposals, review)

    review.write_text(header + first + "b.jpg,0,0,0,0,2,6\n")
    assert review_stats(proposals, review) == {
        "frames": 2,
        "accepted": 1,
        "corrected": 1,
        "discarded": 1,
        "added": 2,
        "total_seconds": 18,
        "mean_seconds_per_frame": 9,
    }

    review.write_text(header + "a.jpg,3,1,1,0,0,12\n" + "b.jpg,0,0,0,0,2,6\n")
    with pytest.raises(ValueError, match="Contagens"):
        review_stats(proposals, review)
