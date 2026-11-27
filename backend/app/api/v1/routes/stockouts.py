
from fastapi import (
    APIRouter,
    Query,
)

from app.api.v1.routes.lifecycle import (
    execute,
    ProductIntelligenceRequest,
)

from app.services.product_intelligence_service import (
    product_intelligence_service,
)


router = APIRouter(

    prefix="/stockouts",

    tags=["Stockout Intelligence"],
)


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


@router.get("/summary")
def summary(

    run_id: str | None = None,

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.summary,

        section="stockouts",

        run_id=run_id,

        allow_stale=allow_stale,
    )


@router.get("/monthly")
def monthly(

    run_id: str | None = None,

    limit: int = Query(100, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="stockout_monthly",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,
    )


@router.get("/series")
def series(

    sku: str | None = None,

    region: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="stockout_series",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,

        Region=region,
    )


@router.get("/records")
def records(

    sku: str | None = None,

    region: str | None = None,

    category: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="stockout_records",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,

        Region=region,

        stockout_category=category,
    )


@router.get("/review")
def review(

    sku: str | None = None,

    region: str | None = None,

    category: str | None = None,

    run_id: str | None = None,

    limit: int = Query(50, ge=1, le=500),

    offset: int = Query(0, ge=0),

    allow_stale: bool = False,
):

    return execute(

        product_intelligence_service.records,

        report="stockout_review",

        run_id=run_id,

        limit=limit,

        offset=offset,

        allow_stale=allow_stale,

        SKU_ID=sku,

        Region=region,

        stockout_category=category,
    )
