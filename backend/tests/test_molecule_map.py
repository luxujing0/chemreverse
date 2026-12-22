"""Tests for RDKit interactive molecule atom-map API and OpenAI-compatible LLM client."""
from app.chemistry.validator import RDKIT_AVAILABLE, build_interactive_molecule_map
from app.services.llm_client import LLMClient


def test_interactive_molecule_map_butyl_furan():
    if not RDKIT_AVAILABLE:
        return
    # Butyl furan-2-carboxylate (NMR-039)
    signals = [
        {"label": "H-a", "ppm": 7.57, "integration": 1, "coupled_to": ["H-b", "H-c"]},
        {"label": "H-b", "ppm": 7.16, "integration": 1, "coupled_to": ["H-a", "H-c"]},
        {"label": "H-c", "ppm": 6.50, "integration": 1, "coupled_to": ["H-a", "H-b"]},
        {"label": "H-d", "ppm": 4.31, "integration": 2, "coupled_to": ["H-e"]},
        {"label": "H-e", "ppm": 1.74, "integration": 2, "coupled_to": ["H-d", "H-f"]},
        {"label": "H-f", "ppm": 1.45, "integration": 2, "coupled_to": ["H-e", "H-g"]},
        {"label": "H-g", "ppm": 0.97, "integration": 3, "coupled_to": ["H-f"]},
    ]
    data = build_interactive_molecule_map("CCCCOC(=O)c1ccco1", signals, width=440, height=260)
    assert data is not None
    assert "<svg" in data["svg"]
    assert len(data["atoms"]) == 7  # 7 H-bearing heavy carbons
    # Every signal should map to at least one heavy atom
    for sig in signals:
        assert len(data["signal_atom_map"][sig["label"]]) >= 1
    # H-d coupled to H-e should map to distinct non-empty atom indices
    assert len(data["coupled_atom_map"]["H-d"]) >= 1
    assert set(data["signal_atom_map"]["H-d"]).isdisjoint(set(data["coupled_atom_map"]["H-d"]))


def test_llm_client_openai_compat_configuration():
    c_none = LLMClient(api_key="", openai_api_key="")
    assert c_none.is_configured is False
    c_openai = LLMClient(api_key="", openai_api_key="sk-test-key", openai_model="deepseek-chat")
    assert c_openai.is_configured is True
