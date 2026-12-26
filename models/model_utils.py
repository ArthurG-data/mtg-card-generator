from datetime import datetime
import json
import os
from pathlib import Path
import pickle
import tempfile
from typing import Dict

REQUIRED_KEYS_BY_MODEL_TYPE: dict[str, set[str]] = {
    "primary_model": {"rarities", "primaries", "posterior_mean"},
    "combo_model": {"rarities", "primaries", "combos_by_primary", "combo_post"},
    "cmc_model": {"rarities", "primaries", "cmc_labels", "posterior_mean"},
    "stat_model": {"rarity_levels", "cmc_levels", "stats_levels", "prob_stats", "prob_cost", "baseline_stats"},
    "stat_model_enhanced": {"model"},
    "color_model": {"color_keys", "global_prior", "posterior_by_type", "posterior_by_cell"},
    "mana_cost_model": {"extra_pip_bins", "global_prior", "posterior_by_rarity", "posterior_by_cell"},
    "keyword_model": {"rarities", "colors", "keywords", "abilities", "kw_count_post", "ab_count_post", "kw_post", "ab_post"},
    "power_level_cost_model": {
        "keyword_cost_lookup",
        "ability_cost_lookup",
        "expected_feature_cost_by_rarity",
        "baseline_by_cmc",
        "cv_r2",
    },
    "subtype_model": {
        "subtypes_by_primary",
        "global_by_primary",
        "by_primary_rarity",
        "counts_summary",
        "n_samples",
    },
}


def validate_model_schema(model: Dict, model_type: str) -> None:
    """Ensure a model dictionary has the expected keys for its model_type."""
    required = REQUIRED_KEYS_BY_MODEL_TYPE.get(model_type)
    if required is None:
        return
    missing = required - set(model.keys())
    if missing:
        raise ValueError(
            f"Model '{model_type}' is missing required keys {sorted(missing)}. "
            f"Found keys: {sorted(model.keys())}"
        )


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def save_model_to_disk(
    model: Dict,
    model_type: str,
    version: str,
    training_df=None,
    file_path: str = "",
    include_training_data: bool = True,
):
    """
    Validate and atomically save a fitted model to disk alongside JSON metadata.
    """
    validate_model_schema(model, model_type)

    to_save = dict(model)
    metadata = dict(to_save.get("_metadata", {}))
    metadata.update(
        {
            "saved_at": datetime.now().isoformat(),
            "model_type": model_type,
            "version": version or metadata.get("version", "1.0"),
            "file_path": str(file_path),
        }
    )

    if training_df is not None:
        metadata.update(
            {
                "training_samples": len(training_df),
                "training_shape": list(training_df.shape),
                "training_columns": list(training_df.columns),
                "training_dtypes": {col: str(dtype) for col, dtype in training_df.dtypes.items()},
            }
        )
        if include_training_data:
            to_save["_training_data"] = training_df.copy()

    to_save["_metadata"] = metadata

    path = Path(file_path)
    _atomic_write_bytes(path, pickle.dumps(to_save, protocol=pickle.HIGHEST_PROTOCOL))

    metadata_path = path.with_suffix(".json")
    serializable_metadata = {
        k: v for k, v in metadata.items() if isinstance(v, (str, int, float, bool, type(None)))
    }
    _atomic_write_bytes(metadata_path, (json.dumps(serializable_metadata, indent=2) + "\n").encode("utf-8"))

    print(f"✓ Model saved to {path}")
    print(f"✓ Metadata saved to {metadata_path}")

    file_size_mb = path.stat().st_size / (1024 * 1024)
    print(f"  File size: {file_size_mb:.2f} MB")
    if "training_samples" in metadata:
        print(f"  Training samples: {metadata['training_samples']}")


def load_model_from_disk(
    model_type: str,
    model_version: str,
    folder_path: str = "models/saved",
    validate: bool = True,
) -> Dict:
    """
    Load a fitted model from disk and optionally validate its schema.
    """
    full_file_name = f"{model_type}_v{model_version}.pkl"
    filepath = Path(folder_path) / full_file_name

    if not filepath.exists():
        available_models = []
        if filepath.parent.exists():
            available_models = sorted(f.name for f in filepath.parent.glob("*.pkl"))

        error_msg = f"Model file not found: {filepath}"
        if available_models:
            error_msg += f"\n\nAvailable models in {filepath.parent}:\n"
            error_msg += "\n".join([f"  - {m}" for m in available_models])

        raise FileNotFoundError(error_msg)

    with open(filepath, "rb") as f:
        model = pickle.load(f)

    if validate:
        validate_model_schema(model, model_type)

    print(f"✓ Model loaded from {filepath}")
    if "_metadata" in model:
        metadata = model["_metadata"]
        print(f"  Model type: {metadata.get('model_type', 'unknown')}")
        print(f"  Version: {metadata.get('version', 'unknown')}")
        print(f"  Saved at: {metadata.get('saved_at', 'unknown')}")
        if "training_samples" in metadata:
            print(f"  Training samples: {metadata['training_samples']}")

    return model

def list_saved_models(models_dir: str = "models/saved") -> list:
    """
    List all saved models in a directory.
    
    Args:
        models_dir: Directory containing saved models
        
    Returns:
        List of tuples (filename, metadata_dict)
    """
    models_path = Path(models_dir)
    
    if not models_path.exists():
        print(f"No models directory found at {models_path}")
        return []
    
    models = []
    for pkl_file in sorted(models_path.glob("*.pkl")):
        metadata_file = pkl_file.with_suffix('.json')
        
        metadata = {}
        if metadata_file.exists():
            with open(metadata_file, 'r') as f:
                metadata = json.load(f)
        
        file_size_mb = pkl_file.stat().st_size / (1024 * 1024)
        metadata['file_size_mb'] = round(file_size_mb, 2)
        
        models.append((pkl_file.name, metadata))
    
    return models


def print_saved_models(models_dir: str = "models/saved"):
    """Print a formatted list of all saved models."""
    models = list_saved_models(models_dir)
    
    if not models:
        print(f"No models found in {models_dir}")
        return
    
    print(f"\n{'='*80}")
    print(f"SAVED MODELS ({len(models)} found)")
    print(f"{'='*80}")
    
    for filename, metadata in models:
        print(f"\n📦 {filename}")
        print(f"   Type: {metadata.get('model_type', 'unknown')}")
        print(f"   Version: {metadata.get('version', 'unknown')}")
        print(f"   Size: {metadata.get('file_size_mb', 'unknown')} MB")
        print(f"   Saved: {metadata.get('saved_at', 'unknown')}")
        if 'training_samples' in metadata:
            print(f"   Training samples: {metadata['training_samples']}")

