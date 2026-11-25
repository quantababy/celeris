
from dataclasses import dataclass
from enum import Enum


class AnomalyType(str, Enum):

    DEMAND_SPIKE = "A01"
    DEMAND_DROP = "A02"
    UNEXPECTED_ZERO = "A03"
    SEASONAL_DEVIATION = "A04"
    ORDERING_CYCLE_DEVIATION = "A05"

    UPWARD_SHIFT = "A06"
    DOWNWARD_SHIFT = "A07"

    PRICE_SCALE_ERROR = "A08"
    REVENUE_INCONSISTENCY = "A09"
    CORRUPTED_RECORD = "A10"

    LIFECYCLE_CONFLICT = "A11"
    BUSINESS_EVENT = "A12"
    STOCKOUT = "A13"
    UNKNOWN_DEMAND = "A14"


class AnomalyCategory(str, Enum):

    STATISTICAL = "statistical"
    SEASONAL = "seasonal"
    STRUCTURAL = "structural"
    DATA_QUALITY = "data_quality"
    MASTER_DATA = "master_data"
    BUSINESS_EVENT = "business_event"
    SUPPLY_CHAIN = "supply_chain"
    UNRESOLVED = "unresolved"


class Severity(str, Enum):

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Resolution(str, Enum):

    REVIEW = "review"
    CONFIRMED_ERROR = "confirmed_error"
    CONFIRMED_EVENT = "confirmed_event"
    CONFIRMED_STOCKOUT = "confirmed_stockout"
    EXPECTED_PATTERN = "expected_pattern"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class AnomalyDefinition:

    code: AnomalyType
    category: AnomalyCategory
    title: str
    description: str


T = AnomalyType
C = AnomalyCategory


TAXONOMY = {

    T.DEMAND_SPIKE: AnomalyDefinition(
        T.DEMAND_SPIKE,
        C.STATISTICAL,
        "Extreme demand spike",
        "Demand significantly exceeds its historical baseline.",
    ),

    T.DEMAND_DROP: AnomalyDefinition(
        T.DEMAND_DROP,
        C.STATISTICAL,
        "Extreme demand drop",
        "Demand significantly falls below its historical baseline.",
    ),

    T.UNEXPECTED_ZERO: AnomalyDefinition(
        T.UNEXPECTED_ZERO,
        C.STATISTICAL,
        "Unexpected zero demand",
        "Zero demand conflicts with established positive demand.",
    ),

    T.SEASONAL_DEVIATION: AnomalyDefinition(
        T.SEASONAL_DEVIATION,
        C.SEASONAL,
        "Seasonal deviation",
        "Demand differs from comparable historical seasonal periods.",
    ),

    T.ORDERING_CYCLE_DEVIATION: AnomalyDefinition(
        T.ORDERING_CYCLE_DEVIATION,
        C.SEASONAL,
        "Ordering-cycle deviation",
        "Observed demand conflicts with an established ordering cycle.",
    ),

    T.UPWARD_SHIFT: AnomalyDefinition(
        T.UPWARD_SHIFT,
        C.STRUCTURAL,
        "Persistent upward shift",
        "Sustained demand increase suggests a new operating regime.",
    ),

    T.DOWNWARD_SHIFT: AnomalyDefinition(
        T.DOWNWARD_SHIFT,
        C.STRUCTURAL,
        "Persistent downward shift",
        "Sustained demand reduction suggests a new operating regime.",
    ),

    T.PRICE_SCALE_ERROR: AnomalyDefinition(
        T.PRICE_SCALE_ERROR,
        C.DATA_QUALITY,
        "Price-scale anomaly",
        "Price is inconsistent with its verified reference.",
    ),

    T.REVENUE_INCONSISTENCY: AnomalyDefinition(
        T.REVENUE_INCONSISTENCY,
        C.DATA_QUALITY,
        "Revenue inconsistency",
        "Revenue does not reconcile with units and unit price.",
    ),

    T.CORRUPTED_RECORD: AnomalyDefinition(
        T.CORRUPTED_RECORD,
        C.DATA_QUALITY,
        "Corrupted record",
        "Record contains unresolved structural or identity issues.",
    ),

    T.LIFECYCLE_CONFLICT: AnomalyDefinition(
        T.LIFECYCLE_CONFLICT,
        C.MASTER_DATA,
        "Lifecycle conflict",
        "Sales conflict with recorded product lifecycle.",
    ),

    T.BUSINESS_EVENT: AnomalyDefinition(
        T.BUSINESS_EVENT,
        C.BUSINESS_EVENT,
        "Business-event demand shock",
        "Demand deviation may be explained by a business event.",
    ),

    T.STOCKOUT: AnomalyDefinition(
        T.STOCKOUT,
        C.SUPPLY_CHAIN,
        "Stockout-constrained demand",
        "Observed shipments may underestimate actual demand.",
    ),

    T.UNKNOWN_DEMAND: AnomalyDefinition(
        T.UNKNOWN_DEMAND,
        C.UNRESOLVED,
        "Unknown demand",
        "Demand cannot be established from available evidence.",
    ),
}


def get_definition(
    code: str | AnomalyType,
) -> AnomalyDefinition:

    return TAXONOMY[AnomalyType(code)]
