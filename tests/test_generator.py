from PIL import Image

from valvemind.generator import IMAGE_SIZE, generate_drawing


def test_generator_returns_valid_gt_and_image():
    image, gt = generate_drawing(seed=7, template=0)
    assert isinstance(image, Image.Image)
    assert image.size == IMAGE_SIZE
    assert gt.valve.type in {"gate", "ball", "globe", "check", "butterfly"}
    assert 50 <= gt.valve.dn <= 600
    assert 10 <= gt.valve.pn <= 100
    assert 8 <= len(gt.bom) <= 14
    assert 4 <= len(gt.dimensions) <= 8
    assert all(line.qty > 0 for line in gt.bom)


def test_generator_is_deterministic():
    image_a, gt_a = generate_drawing(seed=11, template=2)
    image_b, gt_b = generate_drawing(seed=11, template=2)
    assert image_a.tobytes() == image_b.tobytes()
    assert gt_a.model_dump() == gt_b.model_dump()


def test_generator_varies_by_seed():
    _, gt_a = generate_drawing(seed=1, template=0)
    _, gt_b = generate_drawing(seed=2, template=0)
    assert gt_a.drawing_no != gt_b.drawing_no


def test_generate_drawing_renders_overridden_number(monkeypatch):
    import valvemind.generator as gen

    captured = {}

    def fake_render(gt, rng, template, scan=False):
        captured["drawing_no"] = gt.drawing_no
        return Image.new("RGB", (8, 8))

    monkeypatch.setattr(gen, "render_drawing", fake_render)
    _, gt = gen.generate_drawing(seed=3, template=0, drawing_no="TE-GV-0001")
    assert gt.drawing_no == "TE-GV-0001"
    assert captured["drawing_no"] == "TE-GV-0001"


def test_build_dataset_labels_images_with_split_numbers(monkeypatch, tmp_path):
    import random

    import scripts.gen_dataset as gd
    from valvemind.generator import build_gt

    seen = []

    def fake_generate(seed, template, scan=False, drawing_no=None):
        seen.append(drawing_no)
        gt = build_gt(random.Random(1), template).model_copy(
            update={"drawing_no": drawing_no}
        )
        return Image.new("RGB", (4, 4)), gt

    monkeypatch.setattr(gd, "generate_drawing", fake_generate)
    gd.build_dataset(tmp_path, train=2, dev=1, test=1, hard_test=1, seed=5)
    assert seen == [
        "TR-GV-0001",
        "TR-GV-0002",
        "DV-GV-0001",
        "TE-GV-0001",
        "HD-GV-0001",
    ]
