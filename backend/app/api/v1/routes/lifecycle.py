
from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)

from app.pipeline.product_intelligence.product_source import (
    ProductSourceUnavailable,
)

from app.services.product_intelligence_service import (
    product_intelligence_service,
)


router = APIRouter(

    prefix="/lifecycle",

    tags=["Product Lifecycle Intelligence"],
)


class ProductIntelligenceRequest(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    allow_provisional: bool = False

    include_forecast: bool = True

    demand_run_id: str | None = Field(

        default=None,

        min_length=1,

        max_length=128,
    )


def execute(function, **kwargs):

    try:

        return function(**kwargs)

    except ProductSourceUnavailable as error:

        raise HTTPException(

            status_code=409,

            detail=str(error),

        ) from error

    except FileNotFoundError as error:

        raise HTTPException(

            status_code=404,

            detail=str(error),

        ) from error

    except RuntimeError as error:

        raise HTTPException(

            status_code=409,

            detail=str(error),

        ) from error

    except (ValueError, AssertionError) as error:

        raise HTTPException(

            status_code=422,

            detail=str(error),

        ) from error


@router.get("/status")
def status():

    return execute(
        product_intelligence_service.status
    )


@router.post("/run")
def run(
    request: ProductIntelligenceRequest,
):

    return execute(

        product_intelligence_service.run,

        **request.model_dump(),
    )


@router.get("/manifest")
def manifest(
    run_id: str | None = None,
):

    return execute(

        product_intelligence_service.latest,

        run_id=run_id,
    )


@router.get("/summary")
def summary(

    run_id: str | None = None,

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.summary,

        run_id=run_id,

        allow_stale=allow_stale,
    )


@router.get("/dimensions")
def dimensions(

    run_id: str | None = None,

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.dimensions,

        run_id=run_id,

        allow_stale=allow_stale,
    )


@router.get("/products")
def products(

    sku: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="products",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,
    )


@router.get("/portfolio")
def portfolio(

    sku: str | None = None,

    region: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="portfolio",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,

        Region=region,
    )


@router.get("/transitions")
def transitions(

    region: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="transitions",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        Region=region,
    )


@router.get("/exposure")
def exposure(

    sku: str | None = None,

    region: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="exposure",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,

        Region=region,
    )


@router.get("/coldstart")
def coldstart(

    sku: str | None = None,

    region: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="coldstart",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,

        Region=region,
    )


@router.get("/review")
def review(

    sku: str | None = None,

    region: str | None = None,

    priority: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="lifecycle_review",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,

        Region=region,

        priority=priority,
    )
