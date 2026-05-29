"""Signal ingestion modules for HotelPulse.

Each module monitors a specific data source category and produces
normalised Signal objects for the prediction pipeline.
"""

from app.ingestion.sports import SportsIngestion
from app.ingestion.festivals import FestivalIngestion
from app.ingestion.news import NewsIngestion
from app.ingestion.weather import WeatherIngestion
from app.ingestion.social import SocialIngestion
from app.ingestion.marriages import MarriageSeasonIngestion
from app.ingestion.academic import AcademicIngestion
from app.ingestion.govt_holidays import GovtHolidayIngestion
from app.ingestion.pilgrimage import PilgrimageIngestion
from app.ingestion.flight_routes import FlightRoutesIngestion
from app.ingestion.films import FilmsIngestion
from app.ingestion.ota_promotions import OTAPromotionIngestion
from app.ingestion.hotel_closures import HotelClosureIngestion
from app.ingestion.disasters import DisasterIngestion
from app.ingestion.conventions import ConventionIngestion
from app.ingestion.viral_trends import ViralTrendsIngestion
from app.ingestion.govt_policy import GovtPolicyIngestion

__all__ = [
    "SportsIngestion",
    "FestivalIngestion",
    "NewsIngestion",
    "WeatherIngestion",
    "SocialIngestion",
    "MarriageSeasonIngestion",
    "AcademicIngestion",
    "GovtHolidayIngestion",
    "PilgrimageIngestion",
    "FlightRoutesIngestion",
    "FilmsIngestion",
    "OTAPromotionIngestion",
    "HotelClosureIngestion",
    "DisasterIngestion",
    "ConventionIngestion",
    "ViralTrendsIngestion",
    "GovtPolicyIngestion",
]
