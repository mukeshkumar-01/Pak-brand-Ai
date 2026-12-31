"""Real inference tests for YOLOv8n + MobileNetV3 Large + Cosine kNN + Grad-CAM."""

from __future__ import annotations

import numpy as np
import torch
from PIL import Image

from config.settings import FINAL_EVAL_DIR
from services.ai_engine import PakBrandAIEngine


def test_model_loading_and_compatibility(ai_engine: PakBrandAIEngine) -> None:
    health = ai_engine.health_report
    assert health["status"] == "Healthy"
    assert health["num_classes"] == 11
    assert health["feature_dimensions"] == 960
    assert health["reference_vectors"] == 4428
    assert health["class_order_verified"] is True
    assert health["thresholds_verified"] is True
    assert health["weights_strict_loaded"] is True
    # Verify every class is richly represented in the FULL reference bank
    assert sum(health["counts_per_class"].values()) == 4428
    for cls_name, cnt in health["counts_per_class"].items():
        assert cnt >= 300, f"Class {cls_name} expected >=300 refs, got {cnt}"


def test_preprocessing_and_embedding_norm(ai_engine: PakBrandAIEngine) -> None:
    img = Image.new("RGBA", (320, 240), color=(200, 50, 40, 255))
    rgb = ai_engine.preprocess_image(img)
    assert rgb.mode == "RGB"
    emb = ai_engine.extract_embedding(rgb)
    assert emb.shape == (1, 960)
    norm = float(torch.linalg.norm(emb, dim=1).item())
    assert abs(norm - 1.0) < 1e-4


def test_cosine_similarity_exact_formula(ai_engine: PakBrandAIEngine) -> None:
    # Take an actual stored reference vector from class 0 to verify self-similarity formula
    cls_id = 0
    refs = ai_engine.ref_features[ai_engine.ref_labels == cls_id]
    query = refs[0:1]
    expected_scores = query @ refs.T
    expected_sim = expected_scores.topk(5, dim=1).values.mean().item()

    sim, top5, all_scores = ai_engine.compute_similarity(query, cls_id)
    assert abs(sim - expected_sim) < 1e-6
    assert len(top5) == 5
    assert abs(top5[0] - 1.0) < 1e-4
    assert len(all_scores) == 11


def test_unknown_product_handling(ai_engine: PakBrandAIEngine) -> None:
    # Solid plain image should trigger Unknown Product with zero detections
    blank = Image.fromarray(np.full((416, 416, 3), 240, dtype=np.uint8))
    res = ai_engine.verify_image(blank, compute_gradcam=False)
    assert res.visual_status == "Unknown Product"
    assert res.detected_class == "Unknown Product"
    assert res.detection_confidence is None
    assert res.similarity is None
    assert len(res.all_detections) == 0


def test_gradcam_and_inference_on_real_product_batch(ai_engine: PakBrandAIEngine) -> None:
    sample_path = FINAL_EVAL_DIR / "val_batch0_labels.jpg"
    assert sample_path.is_file()
    montage = Image.open(sample_path).convert("RGB")
    w, h = montage.size
    # val_batch0_labels.jpg is a 3x3 montage; slice top-right tile (LU Candi) for real single-product inference
    tile = montage.crop((2 * w // 3, 0, w, h // 3))
    dets = ai_engine.detect_products(tile)
    assert len(dets) >= 1, "Expected YOLOv8n to detect the real product in the 3x3 tile"

    res = ai_engine.verify_image(tile, selected_box_index=0, compute_gradcam=True)
    assert res.detected_class in ai_engine.classes
    assert res.visual_status in ("Visual Match", "Visual Anomaly")
    assert res.similarity is not None and -1.0 <= res.similarity <= 1.0
    assert res.threshold is not None
    assert len(res.top5_scores) == 5
    assert res.annotated_image is not None
    assert res.crop_image is not None
    assert res.gradcam_heatmap is not None
    assert res.gradcam_overlay is not None
    assert res.gradcam_error is None
