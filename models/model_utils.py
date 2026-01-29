from typing import Dict
import pickle, json
from pathlib import Path
from datetime import datetime

def save_model_to_disk(model: Dict, model_type: str, version: str, training_df, file_path: str):
    """
    Save the fitted model to disk.
    
    Args:
        model: Fitted model dictionary
        model_type: Type of the model (e.g., 'neural_network')
    """


    if '_metadata' not in model:
        model['_metadata'] = {}

    model['_training_data'] = training_df.copy()
    
    model['_metadata'].update({
        'saved_at': datetime.now().isoformat(),
        'model_type': model_type,
        'version': version or model.get('_metadata', {}).get('version', '1.0'),
        'file_path': str(file_path),
        'training_samples': len(training_df),
        'training_shape': list(training_df.shape),
        'training_columns': list(training_df.columns),
        'training_dtypes': {col: str(dtype) for col, dtype in training_df.dtypes.items()}
    })
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(file_path, 'wb') as f:
        pickle.dump(model, f, protocol=pickle.HIGHEST_PROTOCOL)

    metadata_path = file_path.with_suffix('.json')
    with open(metadata_path, 'w') as f:
        # Extract only serializable metadata
        serializable_metadata = {
            k: v for k, v in model['_metadata'].items() 
            if isinstance(v, (str, int, float, bool, type(None)))
        }
        json.dump(serializable_metadata, f, indent=2)
    
    print(f"✓ Model saved to {file_path}")
    print(f"✓ Metadata saved to {metadata_path}")
    
     # Print summary
    file_size_mb = file_path.stat().st_size / (1024 * 1024)
    print(f"  File size: {file_size_mb:.2f} MB")
    if 'training_samples' in model['_metadata']:
        print(f"  Training samples: {model['_metadata']['training_samples']}")


def load_model_from_disk(model_type: str,model_version: str, folder_path: str) -> Dict:
    """
    Load a fitted model from disk.
    
    Args:
        model_type: Type of the model (e.g., 'neural_network')
        model_version: Version of the model (e.g., '1.0.0')
        folder_path: Directory containing the saved model file
        
    Returns:
        Loaded model dictionary
        
    Raises:
        FileNotFoundError: If the model file doesn't exist
    """
    full_file_name = f"{model_type}_v{model_version}.pkl"
    file_path = f"{folder_path}/{full_file_name}"
    filepath = Path(file_path)
    
    if not filepath.exists():
        # Try to list available models in the same directory
        available_models = []
        if filepath.parent.exists():
            available_models = [f.name for f in filepath.parent.glob("*.pkl")]
        
        error_msg = f"Model file not found: {filepath}"
        if available_models:
            error_msg += f"\n\nAvailable models in {filepath.parent}:\n"
            error_msg += "\n".join([f"  - {model}" for model in available_models])
        
        raise FileNotFoundError(error_msg)
    
    # Load the model
    with open(filepath, 'rb') as f:
        model = pickle.load(f)
    
    print(f"✓ Model loaded from {filepath}")
    
    # Print model info if metadata exists
    if '_metadata' in model:
        metadata = model['_metadata']
        print(f"  Model type: {metadata.get('model_type', 'unknown')}")
        print(f"  Version: {metadata.get('version', 'unknown')}")
        print(f"  Saved at: {metadata.get('saved_at', 'unknown')}")
        if 'training_samples' in metadata:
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

