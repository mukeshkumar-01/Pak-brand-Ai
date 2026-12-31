"""Real AI inference engine: YOLOv8n detection, MobileNetV3 Large embeddings, cosine kNN, and Grad-CAM."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image, ImageDraw, ImageFont, ImageOps
from torchvision import models
from torchvision.models import MobileNet_V3_Large_Weights
from ultralytics import YOLO

from config.settings import (
    MOBILENET_WEIGHTS_PATH,
    MODEL_CONFIG_PATH,
    REFERENCE_FEATURES_PATH,
    THRESHOLDS_PATH,
    YOLO_MODEL_PATH,
    load_model_config,
    load_thresholds,
)


@dataclass
class DetectionBox:
    """Single YOLOv8n bounding box detection."""

    index: int
    class_id: int
    class_name: str
    confidence: float
    bbox_xyxy: Tuple[int, int, int, int]


@dataclass
class VisualVerificationResult:
    """Full visual analysis result for a selected product detection."""

    visual_status: str  # "Visual Match" | "Visual Anomaly" | "Unknown Product"
    detected_class: str
    detection_confidence: Optional[float]
    similarity: Optional[float]
    threshold: Optional[float]
    similarity_margin: Optional[float]
    top5_scores: List[float] = field(default_factory=list)
    mean_top5_all_classes: Dict[str, float] = field(default_factory=dict)
    selected_box: Optional[DetectionBox] = None
    all_detections: List[DetectionBox] = field(default_factory=list)
    annotated_image: Optional[Image.Image] = None
    crop_image: Optional[Image.Image] = None
    gradcam_heatmap: Optional[Image.Image] = None
    gradcam_overlay: Optional[Image.Image] = None
    gradcam_error: Optional[str] = None
    explanation: str = ""


class PakBrandAIEngine:
    """Loads, validates, and runs the actual supplied trained PakBrand AI models on CPU."""

    def __init__(
        self,
        *,
        yolo_path: Path = YOLO_MODEL_PATH,
        mobilenet_path: Path = MOBILENET_WEIGHTS_PATH,
        reference_path: Path = REFERENCE_FEATURES_PATH,
        thresholds_path: Path = THRESHOLDS_PATH,
        config_path: Path = MODEL_CONFIG_PATH,
    ) -> None:
        self.device = torch.device("cpu")
        self.yolo_path = Path(yolo_path)
        self.mobilenet_path = Path(mobilenet_path)
        self.reference_path = Path(reference_path)
        self.thresholds_path = Path(thresholds_path)
        self.config_path = Path(config_path)

        # Load config & thresholds
        self.config = load_model_config() if self.config_path == MODEL_CONFIG_PATH else self._load_json(self.config_path)
        self.thresholds = load_thresholds() if self.thresholds_path == THRESHOLDS_PATH else {
            k: float(v) for k, v in self._load_json(self.thresholds_path).items()
        }

        self.classes: List[str] = [str(c) for c in self.config["classes"]]
        self.image_size: int = int(self.config.get("image_size", 416))
        self.conf_threshold: float = float(self.config.get("detection_confidence", 0.25))
        self.iou_threshold: float = float(self.config.get("iou_threshold", 0.50))
        self.k_neighbors: int = int(self.config.get("nearest_neighbors", 5))
        self.expected_dims: int = int(self.config.get("feature_dimensions", 960))

        # Validate required files exist
        for p in (self.yolo_path, self.mobilenet_path, self.reference_path, self.thresholds_path, self.config_path):
            if not p.is_file():
                raise FileNotFoundError(f"Required AI model artifact is missing: {p}")

        # 1. Load YOLOv8n detector
        self.yolo = YOLO(str(self.yolo_path))
        self.yolo_names: List[str] = [
            str(self.yolo.names[i]) for i in sorted(self.yolo.names.keys())
        ]

        # 2. Load MobileNetV3 Large feature extractor strictly (classifier -> Identity)
        self.feature_extractor = models.mobilenet_v3_large(weights=None)
        self.feature_extractor.classifier = nn.Identity()
        state_dict = torch.load(str(self.mobilenet_path), map_location=self.device, weights_only=True)
        # Support either raw state_dict or wrapped dict if present
        if isinstance(state_dict, dict) and "state_dict" in state_dict and not any(
            k.startswith("features.") for k in state_dict.keys()
        ):
            state_dict = state_dict["state_dict"]
        self.feature_extractor.load_state_dict(state_dict, strict=True)
        self.feature_extractor.to(self.device)
        self.feature_extractor.eval()

        # Official ImageNet V2 preprocessing matching MobileNetV3 Large DEFAULT weights
        self.preprocess = MobileNet_V3_Large_Weights.DEFAULT.transforms()

        # 3. Load reference feature database
        ref_bundle = torch.load(str(self.reference_path), map_location=self.device, weights_only=False)
        for required_key in ("features", "labels", "classes"):
            if required_key not in ref_bundle:
                raise KeyError(f"reference_features.pt is missing required key: '{required_key}'")

        self.ref_features: torch.Tensor = ref_bundle["features"].to(device=self.device, dtype=torch.float32)
        self.ref_labels: torch.Tensor = ref_bundle["labels"].to(device=self.device, dtype=torch.long)
        self.ref_classes: List[str] = [str(c) for c in ref_bundle["classes"]]

        # Ensure reference vectors are unit-normalized for cosine similarity via dot product
        norms = self.ref_features.norm(dim=1, keepdim=True)
        if not torch.allclose(norms, torch.ones_like(norms), atol=1e-3):
            self.ref_features = F.normalize(self.ref_features, p=2, dim=1)

        # 4. Run strict integrity validation before allowing inference
        self.health_report: Dict[str, Any] = self.validate_compatibility()

    @staticmethod
    def _load_json(path: Path) -> Dict[str, Any]:
        import json

        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def validate_compatibility(self) -> Dict[str, Any]:
        """Validate class ordering, feature dimensions, thresholds, and model shapes."""
        errors: List[str] = []

        if self.ref_features.ndim != 2:
            errors.append(f"Reference features must be 2D, got shape {tuple(self.ref_features.shape)}")
        elif self.ref_features.shape[1] != self.expected_dims:
            errors.append(
                f"Reference feature dim mismatch: expected {self.expected_dims}, got {self.ref_features.shape[1]}"
            )

        if self.ref_labels.ndim != 1 or self.ref_labels.shape[0] != self.ref_features.shape[0]:
            errors.append(
                f"Reference labels length {self.ref_labels.shape[0]} != features rows {self.ref_features.shape[0]}"
            )

        if self.ref_classes != self.classes:
            errors.append(
                f"Reference class ordering mismatch: {self.ref_classes} != config {self.classes}"
            )

        if self.yolo_names != self.classes:
            errors.append(
                f"YOLO class ordering mismatch: {self.yolo_names} != config {self.classes}"
            )

        missing_thresholds = [c for c in self.classes if c not in self.thresholds]
        if missing_thresholds:
            errors.append(f"Missing calibrated thresholds for classes: {missing_thresholds}")

        # Verify MobileNetV3 output dimensionality on dummy shape-check tensor (not used for prediction)
        with torch.inference_mode():
            probe = torch.zeros((1, 3, 224, 224), device=self.device)
            out = self.feature_extractor(probe)
            if out.ndim != 2 or out.shape[1] != self.expected_dims:
                errors.append(
                    f"MobileNetV3 output shape mismatch: expected (1, {self.expected_dims}), got {tuple(out.shape)}"
                )

        if errors:
            raise RuntimeError("AI Model Compatibility Validation Failed:\n- " + "\n- ".join(errors))

        counts_per_class = {
            cls_name: int((self.ref_labels == idx).sum().item())
            for idx, cls_name in enumerate(self.classes)
        }
        return {
            "status": "Healthy",
            "device": str(self.device).upper(),
            "yolo_model": "YOLOv8n",
            "yolo_image_size": self.image_size,
            "yolo_conf": self.conf_threshold,
            "yolo_iou": self.iou_threshold,
            "feature_extractor": "MobileNetV3 Large",
            "feature_dimensions": int(self.ref_features.shape[1]),
            "reference_vectors": int(self.ref_features.shape[0]),
            "num_classes": len(self.classes),
            "counts_per_class": counts_per_class,
            "nearest_neighbors": self.k_neighbors,
            "class_order_verified": True,
            "thresholds_verified": True,
            "weights_strict_loaded": True,
        }

    def preprocess_image(self, image: Image.Image) -> Image.Image:
        """Apply EXIF orientation correction and convert to RGB."""
        return ImageOps.exif_transpose(image).convert("RGB")

    def detect_products(self, image: Image.Image, conf_override: Optional[float] = None) -> List[DetectionBox]:
        """Run YOLOv8n detection on an RGB PIL image."""
        rgb = self.preprocess_image(image)
        conf = self.conf_threshold if conf_override is None else float(conf_override)
        results = self.yolo.predict(
            source=rgb,
            imgsz=self.image_size,
            conf=conf,
            iou=self.iou_threshold,
            device="cpu",
            verbose=False,
        )
        detections: List[DetectionBox] = []
        if not results or results[0].boxes is None or len(results[0].boxes) == 0:
            return detections

        w, h = rgb.size
        boxes = results[0].boxes
        raw_items = []
        for b in boxes:
            cls_id = int(b.cls.item())
            score = float(b.conf.item())
            x1, y1, x2, y2 = [int(round(v)) for v in b.xyxy[0].tolist()]
            x1 = max(0, min(x1, w - 1))
            y1 = max(0, min(y1, h - 1))
            x2 = max(x1 + 1, min(x2, w))
            y2 = max(y1 + 1, min(y2, h))
            cls_name = self.classes[cls_id] if 0 <= cls_id < len(self.classes) else f"Class {cls_id}"
            raw_items.append((score, cls_id, cls_name, (x1, y1, x2, y2)))

        # Sort highest confidence first
        raw_items.sort(key=lambda item: item[0], reverse=True)
        for idx, (score, cls_id, cls_name, xyxy) in enumerate(raw_items):
            detections.append(
                DetectionBox(
                    index=idx,
                    class_id=cls_id,
                    class_name=cls_name,
                    confidence=score,
                    bbox_xyxy=xyxy,
                )
            )
        return detections

    def annotate_image(
        self, image: Image.Image, detections: List[DetectionBox], selected_index: int = 0
    ) -> Image.Image:
        """Draw crisp emerald/slate bounding boxes highlighting the selected product."""
        canvas = self.preprocess_image(image).copy()
        draw = ImageDraw.Draw(canvas)
        w, h = canvas.size
        line_w = max(2, int(round(min(w, h) / 170)))
        font_size = max(13, int(round(min(w, h) / 28)))
        try:
            font = ImageFont.truetype("arial.ttf", font_size)
        except OSError:
            font = ImageFont.load_default()

        for det in detections:
            is_sel = det.index == selected_index
            color = (16, 185, 129) if is_sel else (100, 116, 139)  # Emerald for selected, Slate otherwise
            x1, y1, x2, y2 = det.bbox_xyxy
            draw.rectangle([x1, y1, x2, y2], outline=color, width=line_w if is_sel else max(1, line_w - 1))
            label = f"#{det.index + 1} {det.class_name} ({det.confidence * 100:.1f}%)"
            bbox_txt = draw.textbbox((0, 0), label, font=font)
            tw, th = bbox_txt[2] - bbox_txt[0], bbox_txt[3] - bbox_txt[1]
            ty = max(0, y1 - th - 8)
            draw.rectangle([x1, ty, min(w, x1 + tw + 10), ty + th + 6], fill=color)
            draw.text((x1 + 5, ty + 2), label, fill=(255, 255, 255), font=font)
        return canvas

    def extract_embedding(self, crop_rgb: Image.Image) -> torch.Tensor:
        """Extract an L2-normalized 960-dim feature embedding from the original RGB product crop."""
        tensor = self.preprocess(crop_rgb.convert("RGB")).unsqueeze(0).to(self.device)
        with torch.inference_mode():
            feat = self.feature_extractor(tensor)
            feat = F.normalize(feat.float(), p=2, dim=1)
        return feat

    def compute_similarity(
        self, query_embedding: torch.Tensor, class_id: int
    ) -> Tuple[float, List[float], Dict[str, float]]:
        """
        Compute exact cosine similarity against the k nearest reference vectors of the class.

        Formula:
            refs = features[labels == class_id]
            scores = query @ refs.T
            similarity = scores.topk(5, dim=1).values.mean().item()
        """
        refs = self.ref_features[self.ref_labels == class_id]
        if refs.shape[0] == 0:
            raise ValueError(f"No reference feature vectors available for class_id={class_id}")
        k = min(self.k_neighbors, int(refs.shape[0]))
        scores = query_embedding @ refs.T
        topk_vals = scores.topk(k, dim=1).values
        similarity = float(topk_vals.mean().item())
        top5_list = [float(v) for v in topk_vals.squeeze(0).tolist()]

        # Compute mean top-k similarity against every class for transparent diagnostic chart
        all_class_scores: Dict[str, float] = {}
        for idx, name in enumerate(self.classes):
            c_refs = self.ref_features[self.ref_labels == idx]
            if c_refs.shape[0] == 0:
                continue
            c_k = min(self.k_neighbors, int(c_refs.shape[0]))
            c_sim = float((query_embedding @ c_refs.T).topk(c_k, dim=1).values.mean().item())
            all_class_scores[name] = c_sim

        return similarity, top5_list, all_class_scores

    def generate_gradcam(
        self, crop_rgb: Image.Image, class_id: int
    ) -> Tuple[Optional[Image.Image], Optional[Image.Image], Optional[str]]:
        """
        Genuine similarity-based Grad-CAM computed from gradients of the top-k cosine
        similarity score with respect to MobileNetV3 Large's final convolutional feature map.
        Never produces artificial heatmaps; returns (None, None, error_message) on failure.
        """
        try:
            rgb = crop_rgb.convert("RGB")
            orig_np = np.array(rgb)
            h_orig, w_orig = orig_np.shape[:2]
            if h_orig < 8 or w_orig < 8:
                return None, None, "Product crop is too small for Grad-CAM visualization."

            refs = self.ref_features[self.ref_labels == class_id].detach()
            if refs.shape[0] == 0:
                return None, None, "Reference vectors unavailable for target class."
            k = min(self.k_neighbors, int(refs.shape[0]))

            input_tensor = self.preprocess(rgb).unsqueeze(0).to(self.device)
            input_tensor.requires_grad_(True)

            self.feature_extractor.eval()
            self.feature_extractor.zero_grad(set_to_none=True)

            with torch.enable_grad():
                conv_features = self.feature_extractor.features(input_tensor)
                conv_features.retain_grad()
                pooled = self.feature_extractor.avgpool(conv_features)
                flat = torch.flatten(pooled, 1)
                emb = F.normalize(flat.float(), p=2, dim=1)
                scores = emb @ refs.T
                topk_vals = scores.topk(k, dim=1).values
                target_similarity = topk_vals.mean()
                target_similarity.backward()

            grads = conv_features.grad
            if grads is None:
                return None, None, "Gradient computation returned None for final convolutional activations."

            # Global-average-pool gradients over spatial dimensions to weight feature channels
            weights = grads.mean(dim=(2, 3), keepdim=True)
            cam = torch.relu((weights * conv_features).sum(dim=1, keepdim=True))
            cam_np = cam.squeeze().detach().cpu().numpy()

            cam_max = float(cam_np.max())
            cam_min = float(cam_np.min())
            if not np.isfinite(cam_max) or (cam_max - cam_min) < 1e-8:
                return None, None, "Grad-CAM activation map had zero gradient variance for this input."

            cam_norm = (cam_np - cam_min) / (cam_max - cam_min)
            cam_resized = cv2.resize(cam_norm.astype(np.float32), (w_orig, h_orig), interpolation=cv2.INTER_CUBIC)
            cam_resized = np.clip(cam_resized, 0.0, 1.0)

            heatmap_uint8 = np.uint8(255 * cam_resized)
            heatmap_bgr = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_TURBO)
            heatmap_rgb = cv2.cvtColor(heatmap_bgr, cv2.COLOR_BGR2RGB)

            overlay_rgb = np.uint8(np.clip(0.58 * orig_np.astype(np.float32) + 0.42 * heatmap_rgb.astype(np.float32), 0, 255))
            return Image.fromarray(heatmap_rgb), Image.fromarray(overlay_rgb), None
        except Exception as exc:
            return None, None, f"Grad-CAM unavailable: {type(exc).__name__}: {exc}"

    def verify_image(
        self,
        image: Image.Image,
        *,
        selected_box_index: int = 0,
        compute_gradcam: bool = True,
        conf_override: Optional[float] = None,
    ) -> VisualVerificationResult:
        """End-to-end visual verification: YOLOv8n -> RGB crop -> MobileNetV3 -> Cosine kNN -> Grad-CAM."""
        rgb = self.preprocess_image(image)
        detections = self.detect_products(rgb, conf_override=conf_override)

        if not detections:
            return VisualVerificationResult(
                visual_status="Unknown Product",
                detected_class="Unknown Product",
                detection_confidence=None,
                similarity=None,
                threshold=None,
                similarity_margin=None,
                all_detections=[],
                annotated_image=rgb,
                explanation=(
                    "No supported Pakistani retail product from the 11 trained classes was detected above "
                    f"confidence threshold {(conf_override or self.conf_threshold):.2f}."
                ),
            )

        safe_idx = max(0, min(selected_box_index, len(detections) - 1))
        chosen = detections[safe_idx]
        x1, y1, x2, y2 = chosen.bbox_xyxy
        crop_rgb = rgb.crop((x1, y1, x2, y2))
        annotated = self.annotate_image(rgb, detections, selected_index=safe_idx)

        query_emb = self.extract_embedding(crop_rgb)
        similarity, top5_scores, all_class_scores = self.compute_similarity(query_emb, chosen.class_id)
        threshold = float(self.thresholds[chosen.class_name])
        margin = similarity - threshold

        if similarity >= threshold:
            visual_status = "Visual Match"
            explanation = (
                f"Detected '{chosen.class_name}' ({chosen.confidence * 100:.1f}% confidence). "
                f"Top-{len(top5_scores)} cosine similarity ({similarity:.4f}) meets/exceeds the calibrated "
                f"threshold ({threshold:.4f}, margin {margin:+.4f}). "
                "A visual match alone does not prove authenticity; QR verification is still required."
            )
        else:
            visual_status = "Visual Anomaly"
            explanation = (
                f"Detected '{chosen.class_name}' ({chosen.confidence * 100:.1f}% confidence), but "
                f"top-{len(top5_scores)} cosine similarity ({similarity:.4f}) is BELOW the calibrated "
                f"threshold ({threshold:.4f}, margin {margin:+.4f}). Packaging appearance deviates from "
                "authentic reference samples — manual inspection is recommended."
            )

        hm_img: Optional[Image.Image] = None
        ov_img: Optional[Image.Image] = None
        gc_err: Optional[str] = None
        if compute_gradcam:
            hm_img, ov_img, gc_err = self.generate_gradcam(crop_rgb, chosen.class_id)

        return VisualVerificationResult(
            visual_status=visual_status,
            detected_class=chosen.class_name,
            detection_confidence=chosen.confidence,
            similarity=similarity,
            threshold=threshold,
            similarity_margin=margin,
            top5_scores=top5_scores,
            mean_top5_all_classes=all_class_scores,
            selected_box=chosen,
            all_detections=detections,
            annotated_image=annotated,
            crop_image=crop_rgb,
            gradcam_heatmap=hm_img,
            gradcam_overlay=ov_img,
            gradcam_error=gc_err,
            explanation=explanation,
        )
