from typing import Dict, Any, List
from datetime import datetime
import json

def format_timestamp(timestamp: datetime) -> str:
    """Format datetime to ISO string"""
    return timestamp.isoformat() if timestamp else None

def paginate_results(results: List[Any], page: int, limit: int) -> Dict[str, Any]:
    """Paginate a list of results"""
    start_idx = (page - 1) * limit
    end_idx = start_idx + limit
    paginated_results = results[start_idx:end_idx]
    
    return {
        "results": paginated_results,
        "pagination": {
            "page": page,
            "limit": limit,
            "total": len(results),
            "has_more": end_idx < len(results)
        }
    }

def sanitize_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Remove None values from dictionary"""
    return {k: v for k, v in data.items() if v is not None}

def serialize_model(model) -> Dict[str, Any]:
    """Serialize SQLAlchemy model to dictionary"""
    if hasattr(model, '__dict__'):
        data = {}
        for key, value in model.__dict__.items():
            if not key.startswith('_'):  # Skip private attributes
                if isinstance(value, datetime):
                    data[key] = format_timestamp(value)
                else:
                    data[key] = value
        return data
    return {}

def merge_dicts(dict1: Dict[str, Any], dict2: Dict[str, Any]) -> Dict[str, Any]:
    """Merge two dictionaries, with dict2 values overriding dict1 values"""
    result = dict1.copy()
    result.update(dict2)
    return result