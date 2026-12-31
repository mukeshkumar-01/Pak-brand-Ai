"""Shared pytest fixtures for PakBrand AI."""

from __future__ import annotations

from pathlib import Path

import pytest

from services.ai_engine import PakBrandAIEngine
from services.database import DatabaseService
from services.nfc_service import NFCSimulationService
from services.qr_service import QRAuthService


@pytest.fixture(scope="session")
def ai_engine() -> PakBrandAIEngine:
    return PakBrandAIEngine()


@pytest.fixture()
def temp_db(tmp_path: Path) -> DatabaseService:
    db_path = tmp_path / "test_pakbrand.db"
    return DatabaseService(db_path=db_path)


@pytest.fixture()
def qr_service() -> QRAuthService:
    return QRAuthService(ephemeral=True)


@pytest.fixture()
def nfc_service(temp_db: DatabaseService) -> NFCSimulationService:
    return NFCSimulationService(temp_db)
