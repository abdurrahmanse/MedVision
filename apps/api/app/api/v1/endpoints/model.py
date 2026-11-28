from fastapi import APIRouter, Request

from app.core.errors import APIError

router = APIRouter()


@router.get("")
def get_model_info(request: Request):
    # Report the config of the model that is actually loaded
    config = getattr(getattr(request.app.state, "predictor", None), "model_config", None)
    if not config:
        raise APIError(code="MODEL_UNAVAILABLE", message="Model configuration not found.", status_code=503)
    return {**config, "input_shape": config.get("input_size")}
