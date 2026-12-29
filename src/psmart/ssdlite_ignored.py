"""SSDLite loss for locked data with explicitly ignored shelf regions."""


def compute_partial_loss(model, targets, head_outputs, anchors, matched_idxs):
    """Train known matches and mine eligible background anchors outside ignored regions."""
    import torch
    from torch.nn import functional as F

    logits = head_outputs["cls_logits"]
    regression = head_outputs["bbox_regression"]
    class_targets = torch.zeros(logits.shape[:2], dtype=torch.int64, device=logits.device)
    foreground = torch.stack(matched_idxs) >= 0
    eligible_background = ~foreground
    regression_losses = []
    # The native fixed resize stores (width, height), while targets contain normalized ignore boxes.
    width, height = model.transform.fixed_size
    for index, (target, image_anchors, matches) in enumerate(zip(targets, anchors, matched_idxs, strict=True)):
        positive = foreground[index]
        target_indices = matches[positive]
        class_targets[index, positive] = target["labels"][target_indices]
        encoded = model.box_coder.encode_single(target["boxes"][target_indices], image_anchors[positive])
        regression_losses.append(F.smooth_l1_loss(regression[index, positive], encoded, reduction="sum"))

        ignored = target.get("normalized_ignore_boxes")
        if target.get("ignore_full_image", False):
            eligible_background[index].fill_(False)
        elif ignored is not None and ignored.numel():
            ignored = ignored * ignored.new_tensor([width, height, width, height])
            center = (image_anchors[:, :2] + image_anchors[:, 2:]) * 0.5
            within = (center[:, None, :] >= ignored[None, :, :2]) & (center[:, None, :] <= ignored[None, :, 2:])
            eligible_background[index] &= ~within.all(dim=-1).any(dim=-1)

    per_anchor_loss = F.cross_entropy(logits.transpose(1, 2), class_targets, reduction="none")
    ranking = per_anchor_loss.detach().masked_fill(~eligible_background, -torch.inf).argsort(dim=1, descending=True)
    # Keep a small background budget for images with no class targets, respecting their explicit ignore geometry.
    negative_budget = model.neg_to_pos_ratio * foreground.sum(dim=1, keepdim=True).clamp_min(1)
    selected_background = eligible_background & (ranking.argsort(dim=1) < negative_budget)
    normalizer = foreground.sum().clamp_min(1)
    return {
        "bbox_regression": torch.stack(regression_losses).sum() / normalizer,
        "classification": per_anchor_loss[foreground | selected_background].sum() / normalizer,
    }
