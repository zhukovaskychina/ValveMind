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
