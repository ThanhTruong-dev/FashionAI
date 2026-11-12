"""Lazy factory for the unchanged 3.4 -> 3.5 inference pipeline."""


def load_reference_stylist_session():
    import torch
    from experiments.ai_stylist_v2.pipeline import ReferenceStylistSession

    torch.set_num_threads(4)
    return ReferenceStylistSession()
